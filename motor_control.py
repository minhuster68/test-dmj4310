#!/usr/bin/env python3
"""Control the README's DaMiao motor in position, velocity or torque mode using Linux SocketCAN."""

import argparse
import math
import select
import signal
import socket
import struct
import sys
import time

FRAME = struct.Struct('=IB3x8s')


class Motor:
    def __init__(self, interface, motor_id, feedback_id, timeout):
        self.motor_id = motor_id
        self.feedback_id = feedback_id
        self.timeout = timeout
        self.command_id = 0x200 + motor_id
        self.bus = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
        try:
            self.bus.bind((interface,))
            self.bus.settimeout(timeout)
        except BaseException:
            self.bus.close()
            raise

    def send(self, can_id, data):
        self.bus.send(FRAME.pack(can_id, len(data), data))

    def parameter(self, parameter, value=None):
        # Discard queued frames so a previous query cannot satisfy this request.
        while select.select([self.bus], [], [], 0)[0]:
            self.bus.recv(FRAME.size)
        prefix = struct.pack('<HBB', self.motor_id, 0x33 if value is None else 0x55, parameter)
        self.send(0x7FF, prefix + (bytes(4) if value is None else value))
        deadline = time.monotonic() + self.timeout
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError('Không nhận được phản hồi tham số từ động cơ.')
                self.bus.settimeout(remaining)
                can_id, size, data = FRAME.unpack(self.bus.recv(FRAME.size))
                if can_id == self.feedback_id and size == 8 and data[:4] == prefix:
                    return data[4:]
        finally:
            self.bus.settimeout(self.timeout)

    def read_parameter(self, parameter):
        return self.parameter(parameter)

    def read_float(self, parameter):
        value = struct.unpack("<f", self.read_parameter(parameter))[0]
        if not math.isfinite(value):
            raise RuntimeError("Tham số float không hữu hạn.")
        return value

    def velocity(self, value):
        self.send(self.command_id, struct.pack('<f', value))

    def stop(self):
        errors = []
        for data in (getattr(self, 'neutral', None), bytes.fromhex('FFFFFFFFFFFFFFFD')):
            if data is None:
                continue
            try:
                self.send(self.command_id, data)
            except OSError as exc:
                errors.append(str(exc))
        if errors:
            print('Không gửi được đầy đủ lệnh dừng: ' + '; '.join(errors)
                  + '. Hãy ngắt nguồn động cơ trực tiếp.', file=sys.stderr)


def torque_frame(torque, limits):
    pmax, vmax, tmax = limits
    if any(not math.isfinite(x) or x <= 0 for x in limits):
        raise RuntimeError('PMAX/VMAX/TMAX không hợp lệ.')
    if abs(torque) > tmax:
        raise RuntimeError(f'Torque vượt TMAX={tmax:g} Nm.')
    def encode(value, limit, bits):
        return int((value + limit) / (2 * limit) * ((1 << bits) - 1))
    p = encode(0, pmax, 16)
    v = encode(0, vmax, 12)
    t = encode(torque, tmax, 12)
    # MIT: kp=kd=0, torque feedforward only.
    return bytes((p >> 8, p & 255, v >> 4, (v & 15) << 4,
                  0, 0, t >> 8, t & 255))


def number(value):
    result = float(value)
    if not math.isfinite(result):
        raise argparse.ArgumentTypeError('Giá trị phải là số hữu hạn.')
    return result


def can_id(value):
    result = int(value, 0)
    if not 0 <= result <= 0x7FF:
        raise argparse.ArgumentTypeError('CAN ID phải nằm trong 0..0x7FF.')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('pos', 'vel', 'torque'), default='vel')
    parser.add_argument('--position', type=number, help='góc đích tuyệt đối, rad (tọa độ p_m 0x50)')
    parser.add_argument('--relative', action='store_true', help='position là độ dịch chuyển từ p_m hiện tại')
    parser.add_argument('--torque', type=number, help='mô-men xoắn feedforward, Nm')
    parser.add_argument('--interface', default='can0')
    parser.add_argument('--motor-id', type=can_id, default=1)
    parser.add_argument('--feedback-id', type=can_id, default=0)
    parser.add_argument('--velocity', type=number, default=0.5, help='rad/s; số âm để đảo chiều')
    parser.add_argument('--duration', type=number, default=1.0, help='thời gian chạy, giây')
    parser.add_argument('--rate', type=number, default=25.0, help='tần số gửi lệnh, Hz')
    parser.add_argument('--timeout', type=number, default=1.0)
    parser.add_argument('--read-only', action='store_true', help='chỉ đọc mode và góc, không enable')
    args = parser.parse_args()
    if args.duration <= 0 or args.timeout <= 0 or not 1 <= args.rate <= 1000:
        parser.error('duration và timeout phải > 0; rate phải nằm trong 1..1000 Hz.')
    if not 1 <= args.motor_id <= 0xFF:
        parser.error('motor-id phải nằm trong 1..0xFF để ID điều khiển hợp lệ.')

    if not args.read_only:
        if args.mode == 'pos' and (args.position is None or args.velocity <= 0):
            parser.error('pos cần --position và --velocity > 0 (giới hạn tốc độ).')
        if args.mode == 'torque' and args.torque is None:
            parser.error('torque cần --torque (Nm).')
    if args.relative and args.mode != 'pos':
        parser.error('--relative chỉ dùng với --mode pos.')

    def interrupted(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    motor = None
    armed = False
    try:
        motor = Motor(args.interface, args.motor_id, args.feedback_id, args.timeout)
        mode = struct.unpack('<I', motor.read_parameter(0x0A))[0]
        angle = struct.unpack('<f', motor.read_parameter(0x51))[0]
        print(f'CTRL_MODE={mode}; góc={angle:.5f} rad ({math.degrees(angle):.2f}°)', flush=True)
        if args.read_only:
            return 0
        offsets = {1: 0, 2: 0x100, 3: 0x200, 4: 0x300}
        if mode not in offsets:
            raise RuntimeError(f'Mode hiện tại không hợp lệ: {mode}')
        motor.command_id = args.motor_id + offsets[mode]
        # Disable using the current mode before any parameter write.
        armed = True
        motor.send(motor.command_id, bytes.fromhex('FFFFFFFFFFFFFFFD'))
        desired_mode = {'pos': 2, 'vel': 3, 'torque': 1}[args.mode]
        target = None
        if args.mode == 'pos':
            current = motor.read_float(0x50)
            target = current + args.position if args.relative else args.position
            if not math.isfinite(target):
                raise RuntimeError('Góc đích không hữu hạn.')
            neutral = struct.pack('<ff', current, args.velocity)
            command = struct.pack('<ff', target, args.velocity)
        elif args.mode == 'vel':
            neutral = struct.pack('<f', 0)
            command = struct.pack('<f', args.velocity)
        else:
            limits = tuple(motor.read_float(r) for r in (0x15, 0x16, 0x17))
            neutral = torque_frame(0, limits)
            command = torque_frame(args.torque, limits)
            print(f'MIT limits: PMAX={limits[0]:g}, VMAX={limits[1]:g}, TMAX={limits[2]:g}')
        if mode != desired_mode:
            # Update cleanup ID before the write: a timeout may follow a successful switch.
            motor.command_id = args.motor_id + offsets[desired_mode]
            motor.parameter(0x0A, struct.pack('<I', desired_mode))
            actual = struct.unpack('<I', motor.read_parameter(0x0A))[0]
            if actual != desired_mode:
                motor.command_id = args.motor_id + offsets.get(actual, offsets[mode])
                raise RuntimeError(f'Không chuyển được mode: đọc lại {actual}.')
        motor.neutral = neutral if args.mode != 'pos' else None
        motor.send(motor.command_id, neutral)
        motor.send(motor.command_id, bytes.fromhex('FFFFFFFFFFFFFFFC'))
        print(f'Chạy mode={args.mode}, thời gian={args.duration:g}s; '
              f'position={target}, velocity={args.velocity:g}, torque={args.torque}. Ctrl+C để dừng.', flush=True)
        deadline = time.monotonic() + args.duration
        while time.monotonic() < deadline:
            motor.send(motor.command_id, command)
            time.sleep(max(0, min(1 / args.rate, deadline - time.monotonic())))
        return 0
    except KeyboardInterrupt:
        print('\nĐã nhận yêu cầu dừng.', file=sys.stderr)
        return 130
    except (OSError, TimeoutError, RuntimeError, OverflowError, struct.error) as exc:
        print(f'Lỗi: {exc}', file=sys.stderr)
        return 1
    finally:
        if motor is not None:
            try:
                if armed:
                    # Prevent repeated Ctrl+C from interrupting the stop sequence.
                    signal.signal(signal.SIGINT, signal.SIG_IGN)
                    signal.signal(signal.SIGTERM, signal.SIG_IGN)
                    motor.stop()
            finally:
                motor.bus.close()


if __name__ == '__main__':
    sys.exit(main())
