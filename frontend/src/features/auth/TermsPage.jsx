import { Link } from 'react-router-dom';

export default function TermsPage() {
  return <main className="page auth-terms panel">
    <Link to="/welcome">← NutriPlan</Link>
    <h1>Điều khoản sử dụng và quyền riêng tư</h1>
    <p>Phiên bản 0.1 · NutriPlan là ứng dụng thử nghiệm quản lý bữa ăn gia đình.</p>
    <h2>Tài khoản của bạn</h2>
    <p>Thông tin đăng ký được dùng để tạo tài khoản và mở lại dữ liệu gia đình. Mật khẩu được lưu dưới dạng bản băm. Email và số điện thoại chưa được xác minh qua mã OTP.</p>
    <h2>Quyền sử dụng dữ liệu</h2>
    <p>Đăng ký tài khoản không tự cấp quyền lưu hồ sơ sức khỏe, gửi ảnh ra dịch vụ ngoài hoặc dùng LLM. NutriPlan xin từng quyền ngay khi thao tác cần sử dụng dữ liệu. Bạn có thể xem và thu hồi quyền trong Cài đặt và quyền riêng tư; chia sẻ thống kê sử dụng vẫn là lựa chọn riêng tại Cài đặt.</p>
    <h2>Thông tin hỗ trợ</h2>
    <p>Kết quả nhận diện, dinh dưỡng và thực đơn cần được kiểm tra trước khi sử dụng. Nội dung hỗ trợ không thay thế tư vấn của bác sĩ.</p>
    <p>Hãy giữ kín mật khẩu và đăng xuất khi dùng thiết bị chung.</p>
  </main>;
}
