# Chạy thử DaMiao DM-J4310-2EC V1.2 trên Ubuntu

Hướng dẫn đưa một động cơ **DM-J4310-2EC V1.2** lên bàn thử bằng adapter **DaMiao DM-USB2FDCAN một kênh**. Quy trình đã chạy trên Ubuntu 22.04, dùng SocketCAN và `can-utils` để đọc chế độ điều khiển, đọc góc trục ra và thử quay chậm trong Velocity Mode.

## 1. Chuẩn bị

| Thành phần | Cần chuẩn bị |
| --- | --- |
| Máy chạy thử | Ubuntu 22.04, quyền `sudo` để cấu hình cổng CAN |
| Adapter | DaMiao DM-USB2FDCAN **một kênh** và cáp USB có dây dữ liệu |
| Động cơ | DaMiao DM-J4310-2EC V1.2, dây nguồn/CAN đúng pinout và nguồn DC đúng định mức ghi trên tem |
| Phần mềm trên Ubuntu | Driver kernel `gs_usb`, `ip` và gói `can-utils` |
| Công cụ nạp lần đầu | Windows, `USB2CANFD_UpdateTool.zip` và `dm_usb2canfd_gsusb_1003.enc` |

Các ví dụ dùng giao diện `can0`, CAN Classic **1 Mbit/s**, CAN ID động cơ **`0x01`** và ID phản hồi **`0x000`**. Đây là cấu hình đã đọc và chạy được trên bộ thử. Nếu động cơ đã được cấu hình khác, lấy CAN ID, bitrate và chế độ điều khiển thực tế trước khi gửi lệnh.

Trên Ubuntu, dùng `apt` để cài `can-utils` nếu máy chưa có gói này.

```bash
sudo apt update
sudo apt install can-utils
```

## 2. Kiểm tra adapter và nạp firmware nếu cần

### 2.1 Kiểm tra firmware đang dùng

Cắm riêng adapter vào USB laptop. Có thể giữ nguồn động cơ tắt trong toàn bộ phần này vì cáp USB cấp nguồn cho adapter.

```bash
lsusb
ip -br link show type can
```

| Kết quả | Bước tiếp theo |
| --- | --- |
| Adapter có ID USB `1d50:606f` và Ubuntu hiện `can0` hoặc một giao diện CAN khác | Chuyển sang mục 3 |
| Adapter có ID USB `1d50:606f` nhưng chưa hiện giao diện CAN | Chạy `sudo modprobe gs_usb`, rồi kiểm tra lại với `ip -br link show type can` |
| Adapter hiện ID USB `34b7:6877` như firmware gốc trên bộ thử | Thực hiện mục 2.2 để chuyển sang firmware SocketCAN |
| `lsusb` chưa hiện adapter | Cắm lại trực tiếp vào laptop, thử một cổng USB hoặc cáp dữ liệu khác và xem log USB theo mục 6 |

Tên thiết bị USB có thể hiện là `DM-USB2FDCAN` hoặc là tên do cơ sở dữ liệu USB hiển thị. Dùng **ID USB** và **giao diện CAN** để đối chiếu.

### 2.2 Nạp firmware SocketCAN một lần trên Windows

Nếu hai file đã đi kèm thư mục được gửi, dùng chúng trực tiếp. Nếu cần tải lại từ kho chính thức của DaMiao, lấy hai file trên Ubuntu bằng các lệnh dưới đây. Nếu máy chưa có `git`, cài bằng `sudo apt install git`.

```bash
mkdir -p ~/damiao-downloads
cd ~/damiao-downloads

git clone --depth 1 https://gitee.com/kit-miao/usb2canfd.git damiao-adapter-fw &&
cp 'damiao-adapter-fw/固件/socketcan/gsusb免驱固件/dm_usb2canfd_gsusb_1003.enc' .

git clone --depth 1 https://gitee.com/kit-miao/usb2canfd-upgrade-tool.git damiao-updater &&
cp 'damiao-updater/安装包/USB2CANFD系列升级工具.zip' USB2CANFD_UpdateTool.zip
```

1. Chép `USB2CANFD_UpdateTool.zip` và `dm_usb2canfd_gsusb_1003.enc` sang Windows. Giải nén toàn bộ ZIP, rồi mở `CANFD_UpdateTool.Desktop.exe` trong thư mục đã giải nén.
2. Cắm adapter. Bấm nút **↻** cạnh `设备列表` để làm mới danh sách, bấm **▼** để chọn `usb2fdcan`, rồi bấm `开启` để mở thiết bị. Mục `设备版本` sẽ hiện phiên bản mà công cụ đọc được. Bộ thử ban đầu hiện `app v1.0.0.3`.
3. Bấm `固件选择`, chọn đúng **`dm_usb2canfd_gsusb_1003.enc`** cho adapter một kênh, rồi bấm `固件升级`. Giữ nguyên cáp USB cho đến khi thấy thông báo **`固件升级完成`**.
4. Rút adapter, chuyển về Ubuntu và cắm lại. Kiểm tra `lsusb` và `ip -br link show type can` như mục 2.1. Trạng thái `DOWN` là bình thường trước khi bật giao diện.

Firmware được lưu trên adapter. Hai file nạp chỉ cần giữ để dự phòng, còn quy trình chạy hằng ngày thực hiện trên Ubuntu.

## 3. Đi dây và bật SocketCAN

Đấu dây khi nguồn động cơ đang tắt. Nối `CAN_H` của adapter với `CAN_H` của động cơ, và `CAN_L` với `CAN_L`. Dùng nguồn riêng cho động cơ, kiểm tra đúng cực nguồn và đúng pinout đầu nối. Nếu cần rà điện trở kết thúc bus, CAN dùng **120 Ω ở mỗi đầu vật lý**. Adapter DaMiao có công tắc điện trở kết thúc 120 Ω, vì vậy kiểm tra phần cứng hiện có trước khi thêm điện trở.

Lệnh sau liệt kê tên các giao diện CAN trên Ubuntu.

```bash
ip -br link show type can
```

Nếu tên thực tế khác `can0`, thay `can0` trong các lệnh còn lại. Dùng `ip` để bật giao diện ở 1 Mbit/s và kiểm tra lại cấu hình.

```bash
sudo ip link set dev can0 up type can bitrate 1000000
ip -details link show dev can0
```

Nếu giao diện đang bật với cấu hình cũ và lệnh báo `Device or resource busy`, dùng hai lệnh sau để hạ giao diện rồi đặt lại bitrate.

```bash
sudo ip link set dev can0 down
sudo ip link set dev can0 up type can bitrate 1000000
```

Kiểm tra giao diện có cờ `UP` và dòng `bitrate 1000000`. Bật nguồn riêng cho động cơ để bắt đầu đọc phản hồi.

## 4. Kiểm tra phản hồi trước khi chạy

Mở **terminal 1** và giữ `candump` chạy trong lúc thử.

```bash
candump -x can0
```

Ở **terminal 2**, gửi lần lượt lệnh đọc chế độ điều khiển và góc trục ra.

```bash
cansend can0 7FF#0100330A00000000
cansend can0 7FF#0100335100000000
```

| Lệnh | Kết quả cần xem |
| --- | --- |
| `7FF#0100330A00000000` | Đọc `CTRL_MODE` (`0x0A`). Frame `RX` có tiền tố `01 00 33 0A`. Giá trị `03 00 00 00` là **Velocity Mode**. |
| `7FF#0100335100000000` | Đọc `xout` (`0x51`). Frame `RX` có tiền tố `01 00 33 51`. Bốn byte cuối là `float32` little-endian, đơn vị radian. |

Trên bộ thử, `candump` ghi được hai frame phản hồi sau.

```text
can0  RX - -  000   [8]  01 00 33 0A 03 00 00 00
can0  RX - -  000   [8]  01 00 33 51 26 41 38 BD
```

Ở đây `000` là ID CAN phản hồi. Giá trị `26 41 38 BD` tương ứng khoảng `-0,04498 rad` hay `-2,58°`. Góc sẽ tùy vị trí trục trên từng bộ. Lấy frame **`RX`** để xác nhận phản hồi, còn dòng `TX` ghi lệnh do máy tính gửi. Chỉ dùng bài thử tốc độ ở mục 5 sau khi đọc được `CTRL_MODE = 3`.

## 5. Chạy thử Velocity Mode

Cố định chắc thân động cơ, để trục ra không tải và giữ tay, dây, dụng cụ ngoài vùng quay. Giữ công tắc nguồn trong tầm tay. Để `candump` tiếp tục chạy ở terminal 1.

Trong Velocity Mode, ID gửi lệnh là `0x200 + CAN ID động cơ`, tức `0x201` với động cơ ID `0x01`. Gói dưới đây đặt tốc độ `0`, gửi `Enable`, rồi đặt **0,5 rad/s trong khoảng một giây**. Khi khối lệnh kết thúc hoặc nhận `Ctrl+C`, nó gửi lại tốc độ `0` và `Disable`.

Chạy nguyên khối lệnh ở terminal 2 để thử quay.

```bash
bash <<'BASH'
set -e

stop_motor() {
  cansend can0 201#00000000 || true
  cansend can0 201#FFFFFFFFFFFFFFFD
}

trap stop_motor EXIT
trap 'exit 130' INT TERM

cansend can0 201#00000000
cansend can0 201#FFFFFFFFFFFFFFFC

for ((i=0; i<25; i++)); do
  cansend can0 201#0000003F
  sleep 0.04
done
BASH
```

Nếu muốn gửi `Disable` riêng khi bus vẫn thông, dùng `cansend can0 201#FFFFFFFFFFFFFFFD`. Nếu động cơ chuyển động bất thường hoặc mất kết nối CAN trong lúc thử, ngắt nguồn động cơ trực tiếp. Khi kết thúc buổi thử, xác nhận trục đã dừng rồi tắt nguồn động cơ.

## 6. Xử lý lỗi thường gặp

| Hiện tượng | Cách kiểm tra tiếp |
| --- | --- |
| Cắm adapter nhưng `lsusb` chưa hiện thiết bị | Rút adapter, chạy `sudo journalctl -kf -n 0`, rồi cắm lại và xem sự kiện mới. Nếu chưa có sự kiện USB, thử một cổng USB hoặc cáp dữ liệu khác. |
| `lsusb` thấy `1d50:606f` nhưng chưa có `can0` | Chạy `sudo modprobe gs_usb`, kiểm tra toàn bộ giao diện với `ip -br link show type can` và xem các dòng `gs_usb` trong log kernel. Có thể tên giao diện là `can1` hoặc tên khác. |
| `candump` chỉ hiện `TX` | Kiểm tra động cơ đã được cấp nguồn riêng, đúng dây `CAN_H` / `CAN_L`, đúng bitrate và CAN ID. Chạy `ip -details -statistics link show dev can0` để xem trạng thái bus và số liệu lỗi trước khi thử lại. |
| `can0` ở `BUS-OFF` | Sửa nguyên nhân trên đường CAN trước, sau đó hạ và bật lại giao diện theo mục 3. Dùng lệnh đọc `CTRL_MODE` để kiểm tra lại phản hồi. |
| Đọc được tham số nhưng thử quay chưa được | Kiểm tra `CTRL_MODE = 3`, ID điều khiển là `0x201` cho motor ID `0x01`, và có phản hồi sau lệnh `Enable`. |
| Sau khi rút cắm lại, `can0` ở `DOWN` | Bật lại bằng `sudo ip link set dev can0 up type can bitrate 1000000`. |

## 7. Thứ tự chạy lại hằng ngày

1. Cắm adapter và xác nhận tên giao diện CAN.
2. Nếu giao diện đang `DOWN`, bật lại ở bitrate đã xác nhận.
3. Cấp nguồn cho động cơ. Dùng lệnh đọc ở mục 4 để xác nhận `RX`.
4. Chạy bài thử ở mục 5 hoặc phần mềm điều khiển của dự án. Kết thúc bằng `Disable`.

Các lệnh SocketCAN chạy từ bất kỳ thư mục nào. Bộ SDK, log USB và các script chẩn đoán cũ có thể để riêng. Nếu gửi trọn bộ để người khác tự nạp adapter, gửi kèm README, file `.enc` và ZIP công cụ nạp, hoặc hướng họ tải theo mục 2.2.

## Tài liệu tham khảo

- [Kho tài liệu động cơ DM-J4310-2EC của DaMiao](https://github.com/dmBots/DM-J4310-2EC)
- [Manual DM-J4310-2EC V1.2 và bảng giao thức CAN](https://wiki.aifitlab.com/damiao-docs/dm-j4310-2ec-v12-motor-instruction-manual)
- [Kho firmware adapter một kênh](https://gitee.com/kit-miao/usb2canfd) và [công cụ nạp của DaMiao](https://gitee.com/kit-miao/usb2canfd-upgrade-tool)
- [Tài liệu Linux SocketCAN](https://docs.kernel.org/networking/can.html) và [can-utils](https://github.com/linux-can/can-utils)

## 8. Script Python: position, velocity, torque

`motor_control.py` dùng SocketCAN của Linux, không cần cài thêm thư viện Python.
Mặc định: `can0`, motor ID `0x01`, feedback ID `0x000`.

```bash
# Chỉ đọc mode và góc, không Enable hoặc đổi mode
python3 motor_control.py --read-only

# Vận tốc 0.5 rad/s trong 1 giây
python3 motor_control.py --mode vel --velocity 0.5 --duration 1

# Dịch thêm 0.1 rad từ vị trí hiện tại, giới hạn tốc độ 0.2 rad/s
python3 motor_control.py --mode pos --position 0.1 --relative --velocity 0.2 --duration 2

# Đi tới góc tuyệt đối 0.3 rad, giới hạn tốc độ 0.2 rad/s
python3 motor_control.py --mode pos --position 0.3 --velocity 0.2 --duration 3

# Torque feedforward 0.1 Nm trong 1 giây
python3 motor_control.py --mode torque --torque 0.1 --duration 1
```

`pos` dùng Position-Velocity Mode (2), `vel` dùng Velocity Mode (3),
`torque` dùng MIT Mode (1) với Kp=Kd=0. Script Disable trước khi chuyển mode,
đọc lại CTRL_MODE để xác nhận rồi mới Enable. Mode được thay đổi trong RAM,
không lưu flash. Nên bắt đầu khi trục đứng yên.

Góc đích của `pos` dùng tọa độ điều khiển `p_m` (0x50); `--relative` cộng
vào giá trị này. Góc `xout` (0x51) in lúc đầu là giá trị encoder trục ra,
có thể khác tọa độ điều khiển. `--duration` là thời gian gửi lệnh, không phải
cam kết đã tới đích. Khi hết thời gian hoặc Ctrl+C, script Disable và thả trục,
không tiếp tục giữ vị trí. Với vel/torque, gửi lệnh 0 trước Disable.

Torque được mã hóa theo PMAX/VMAX/TMAX đọc trực tiếp từ motor; giá trị ngoài
TMAX bị từ chối. Lượng tử hóa MIT có thể khiến lệnh 0 lệch rất nhỏ.
Torque không giới hạn tốc độ: trục không tải có thể tăng tốc liên tục.
Cố định động cơ, dùng giá trị nhỏ khi thử; nếu mất CAN thì ngắt nguồn trực tiếp.

Đổi kết nối bằng `--interface can1 --motor-id 0x01 --feedback-id 0x000`.
Xem các tùy chọn bằng `python3 motor_control.py --help`.
