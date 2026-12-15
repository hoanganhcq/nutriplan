import Icon from '../../components/Icon.jsx';

const features = [
  { icon: 'family', title: 'Quản lý hồ sơ gia đình', description: 'Lưu thông tin về tình trạng sức khỏe, dị ứng và sở thích ăn uống của từng thành viên.' },
  { icon: 'camera', title: 'Phân tích bữa ăn từ ảnh', description: 'Chụp hoặc tải ảnh để AI nhận diện món và ước lượng khẩu phần. Bạn có thể chỉnh lại tên món hoặc khẩu phần trước khi xem lượng calo và các dưỡng chất chính.' },
  { icon: 'plate', title: 'Đánh giá bữa ăn cho từng người', description: 'Xem món nào phù hợp, món nào nên hạn chế và vì sao. Với cùng một mâm cơm, bạn có thể chuyển giữa các hồ sơ để xem đánh giá riêng cho từng thành viên.' },
  { icon: 'menu', title: 'Gợi ý và điều chỉnh thực đơn', description: 'Nhận gợi ý dựa trên tình trạng sức khỏe, dị ứng và sở thích. Bạn có thể giữ lại món muốn nấu, đổi sang món khác hoặc tạo lại thực đơn khi cần thêm ý tưởng.' },
];

export default function SystemIntroduction() {
  return <section id="how" className="system-introduction" aria-labelledby="family-care-title">
    <div className="system-introduction__story">
      <span className="eyebrow">CHĂM CHÚT TỪNG BỮA CƠM NHÀ</span>
      <h2 id="family-care-title">Chăm sóc gia đình từ những bữa ăn mỗi ngày</h2>
      <p>Ngày nay, giữa công việc, học tập và những bộn bề thường nhật, việc chuẩn bị một bữa cơm hợp khẩu vị và phù hợp với sức khỏe của cả nhà đôi khi cần nhiều cân nhắc. Người lớn tuổi có thể cần ăn nhạt hơn, một thành viên cần tránh thực phẩm gây dị ứng, còn người khác lại có nhu cầu dinh dưỡng riêng. Từ câu hỏi quen thuộc “Hôm nay nhà mình ăn gì?”, người chuẩn bị bữa cơm còn muốn biết món nào phù hợp với từng người và có thể thay đổi ra sao để cả nhà vẫn ăn ngon miệng.</p>
    </div>
    <div className="system-introduction__overview">
      <h2>Giới thiệu hệ thống và chức năng</h2>
      <p>Ứng dụng giúp bạn chăm chút cho bữa cơm gia đình, từ việc xem các món đang có trên bàn ăn đến việc lên thực đơn cho những bữa tiếp theo. Dựa trên ảnh bữa ăn và hồ sơ của từng thành viên, hệ thống đưa ra đánh giá dễ hiểu và gợi ý món để bạn cân nhắc, điều chỉnh theo thói quen ăn uống của cả nhà.</p>
    </div>
    <div className="system-introduction__features">{features.map(({ icon, title, description }) =>
      <article key={title}><span className="system-introduction__icon"><Icon name={icon} size={26} /></span><h3>{title}</h3><p>{description}</p></article>,
    )}</div>
  </section>;
}
