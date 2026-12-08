import contextlib
import io
import struct
import unittest
from unittest.mock import patch
import motor_control as mc


class FakeMotor:
    instances = []

    def __init__(self, *args):
        self.command_id = 0x201
        self.sent = []
        self.mode = 3
        self.bus = self
        self.closed = False
        self.instances.append(self)

    def read_parameter(self, reg):
        return struct.pack('<I', self.mode) if reg == 10 else struct.pack('<f', 0.25)

    def read_float(self, reg):
        return {0x50: 0.25, 0x15: 12.5, 0x16: 30, 0x17: 10}[reg]

    def parameter(self, reg, value):
        self.mode = struct.unpack('<I', value)[0]
        return value

    def send(self, can_id, data):
        self.sent.append((can_id, data))

    stop = mc.Motor.stop

    def close(self):
        self.closed = True


class ProtocolTests(unittest.TestCase):
    def test_torque_mapping_and_zero_gains(self):
        for torque, expected in [(-10, 0), (0, 2047), (10, 4095)]:
            data = mc.torque_frame(torque, (12.5, 30, 10))
            self.assertEqual(((data[6] & 15) << 8) | data[7], expected)
            self.assertEqual(((data[3] & 15) << 8) | data[4], 0)
            self.assertEqual((data[5] << 4) | (data[6] >> 4), 0)
        with self.assertRaises(RuntimeError):
            mc.torque_frame(11, (12.5, 30, 10))

    def test_modes_switch_commands_and_cleanup(self):
        cases = [(['--mode', 'vel'], 3, 0x201, struct.pack('<f', 0.5)),
                 (['--mode', 'pos', '--position', '0.1', '--relative'],
                  2, 0x101, struct.pack('<ff', 0.35, 0.5)),
                 (['--mode', 'torque', '--torque', '0.1'],
                  1, 1, mc.torque_frame(0.1, (12.5, 30, 10)))]
        for argv, mode, can_id, command in cases:
            with self.subTest(mode=mode), patch.object(mc, 'Motor', FakeMotor), patch(
                    'sys.argv', ['motor_control.py', *argv, '--duration', '0.001']), patch(
                    'signal.signal'), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(mc.main(), 0)
                motor = FakeMotor.instances[-1]
                self.assertEqual(motor.mode, mode)
                self.assertIn((can_id, command), motor.sent)
                self.assertEqual(motor.sent[-1], (can_id, bytes.fromhex('FFFFFFFFFFFFFFFD')))
                self.assertTrue(motor.closed)

    def test_read_only_does_not_send_control(self):
        with patch.object(mc, 'Motor', FakeMotor), patch('sys.argv', ['motor_control.py', '--read-only']), patch('signal.signal'), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(mc.main(), 0)
            self.assertEqual(FakeMotor.instances[-1].sent, [])


if __name__ == '__main__':
    unittest.main()
