import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Button, Card, Notice } from '../../components';
import { profileApi } from '../../services/profileApi.js';
import heroMealImg from '../../assets/hero-meal.jpg';
import './capture.css';

const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const ACCEPTED_ATTR = '.jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp';
const MAX_FILE_BYTES = 10 * 1024 * 1024; // 10 MB

const MEAL_PERIODS = [
  { value: 'breakfast', label: 'Bữa sáng' },
  { value: 'lunch', label: 'Bữa trưa' },
  { value: 'dinner', label: 'Bữa tối' },
  { value: 'snack', label: 'Bữa phụ' },
];

function formatFileSize(bytes) {
  if (!bytes || bytes <= 0) return 'Ảnh mẫu sẵn có';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function validateImageFile(file) {
  if (!file) return 'Bạn chưa chọn tệp ảnh nào.';
  const isImageType =
    ACCEPTED_TYPES.includes(file.type) || /\.(jpe?g|png|webp)$/i.test(file.name || '');
  if (!isImageType) {
    return 'Chỉ hỗ trợ ảnh định dạng JPG, PNG hoặc WebP. Bạn chọn lại tệp ảnh khác nhé.';
  }
  if (file.size > MAX_FILE_BYTES) {
    return 'Ảnh đang lớn hơn 10 MB. Bạn chọn ảnh nhẹ hơn để tải lên nhanh hơn nhé.';
  }
  return '';
}

export default function CapturePage() {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null); // { name, size, previewUrl, isObjectUrl, isSample }
  const [dimensions, setDimensions] = useState(null); // { width, height }
  const [mealPeriod, setMealPeriod] = useState('lunch');
  const [cookingNote, setCookingNote] = useState('');
  const [isDragging, setIsDragging] = useState(false);
  const [fileError, setFileError] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [activeProfile, setActiveProfile] = useState(null);

  // Đọc hồ sơ đang dùng (nếu đã lưu ở trang Gia đình) để hiển thị ngữ cảnh thân thuộc
  useEffect(() => {
    let active = true;
    profileApi
      .ensureSession()
      .then(() => profileApi.listProfiles())
      .then((list) => {
        if (!active || !list.length) return;
        const current = list.find((p) => p.active) ?? list[0];
        setActiveProfile(current);
      })
      .catch(() => {
        /* Không chặn luồng tải ảnh nếu chưa có hồ sơ */
      });
    return () => {
      active = false;
    };
  }, []);

  const revokeIfObjectUrl = (fileObj) => {
    if (fileObj?.isObjectUrl && fileObj.previewUrl) {
      URL.revokeObjectURL(fileObj.previewUrl);
    }
  };

  const applyFile = (file) => {
    const errorMsg = validateImageFile(file);
    if (errorMsg) {
      setFileError(errorMsg);
      if (fileInputRef.current) fileInputRef.current.value = '';
      return;
    }

    revokeIfObjectUrl(selectedFile);
    const previewUrl = URL.createObjectURL(file);
    setFileError('');
    setDimensions(null);
    setSelectedFile({
      name: file.name,
      size: file.size,
      previewUrl,
      isObjectUrl: true,
      isSample: false,
    });
  };

  const handleFileChange = (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    applyFile(file);
  };

  const handleOpenPicker = () => {
    setFileError('');
    fileInputRef.current?.click();
  };

  const handleUseSample = () => {
    revokeIfObjectUrl(selectedFile);
    setFileError('');
    setDimensions(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
    setSelectedFile({
      name: 'mam-com-gia-dinh-mau.jpg',
      size: 0,
      previewUrl: heroMealImg,
      isObjectUrl: false,
      isSample: true,
    });
  };

  const handleCancelImage = () => {
    revokeIfObjectUrl(selectedFile);
    setSelectedFile(null);
    setDimensions(null);
    setFileError('');
    setAnalyzing(false);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleDragOver = (event) => {
    event.preventDefault();
    if (!isDragging) setIsDragging(true);
  };

  const handleDragLeave = (event) => {
    event.preventDefault();
    if (event.currentTarget.contains(event.relatedTarget)) return;
    setIsDragging(false);
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setIsDragging(false);
    const file = event.dataTransfer?.files?.[0];
    if (!file) return;
    applyFile(file);
  };

  const handleAnalyze = () => {
    if (!selectedFile || analyzing) return;
    setAnalyzing(true);
    window.setTimeout(() => {
      setAnalyzing(false);
      navigate('/nhan-dien', {
        state: {
          fromCapture: true,
          previewUrl: selectedFile.previewUrl,
          fileName: selectedFile.name,
          periodLabel: MEAL_PERIODS.find((p) => p.value === mealPeriod)?.label || 'Bữa trưa',
          cookingNote: cookingNote.trim(),
        },
      });
    }, 450);
  };

  const periodLabel = MEAL_PERIODS.find((p) => p.value === mealPeriod)?.label ?? 'Bữa trưa';

  return (
    <div className="capture-page">
      <header className="capture-banner">
        <div className="capture-banner__inner">
          <h1 className="capture-banner__title">Tải ảnh bữa ăn</h1>
          <p className="capture-banner__subtitle">
            Chọn ảnh mâm cơm từ máy để xem trước cho rõ, đổi hoặc hủy ảnh bất cứ lúc nào trước khi
            kiểm tra mức phù hợp cho từng người trong nhà.
          </p>
        </div>
      </header>

      <div className="capture-layout">
        <Card className="capture-card">
          {/* Input chọn tệp ẩn dùng chung cho cả nút chọn và khu vực kéo thả */}
          <input
            ref={fileInputRef}
            id="meal-photo-input"
            type="file"
            accept={ACCEPTED_ATTR}
            className="sr-only"
            onChange={handleFileChange}
            data-testid="meal-file-input"
          />

          {!selectedFile ? (
            <div className="capture-empty">
              <div
                className={`capture-dropzone${isDragging ? ' capture-dropzone--active' : ''}`}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
              >
                <p className="capture-dropzone__title">Chọn ảnh mâm cơm từ máy tính</p>
                <p className="capture-dropzone__desc">
                  Kéo thả ảnh vào khung này hoặc bấm nút bên dưới. Hỗ trợ ảnh JPG, PNG, WebP tối đa
                  10 MB.
                </p>

                <div className="capture-dropzone__actions">
                  <Button
                    type="button"
                    size="lg"
                    className="btn--pill capture-btn-primary"
                    onClick={handleOpenPicker}
                  >
                    Chọn ảnh từ máy
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    size="lg"
                    className="btn--pill"
                    onClick={handleUseSample}
                  >
                    Thử với ảnh mâm cơm mẫu
                  </Button>
                </div>
              </div>

              {fileError && (
                <Notice tone="error" title="Chưa tải được ảnh" data-testid="file-error">
                  {fileError}
                </Notice>
              )}
            </div>
          ) : (
            <div className="capture-preview" data-testid="image-preview">
              <div className="capture-preview__head">
                <div>
                  <h2 className="capture-preview__title">Xem trước ảnh bữa ăn</h2>
                  <p className="capture-preview__meta" data-testid="image-meta">
                    <span>{selectedFile.name}</span>
                    <span className="capture-meta-sep" aria-hidden="true">/</span>
                    <span>{formatFileSize(selectedFile.size)}</span>
                    {dimensions && (
                      <>
                        <span className="capture-meta-sep" aria-hidden="true">/</span>
                        <span>
                          {dimensions.width} × {dimensions.height} px
                        </span>
                      </>
                    )}
                  </p>
                </div>

                <div className="capture-preview__quick-actions">
                  <Button
                    type="button"
                    variant="secondary"
                    className="btn--pill"
                    onClick={handleOpenPicker}
                    disabled={analyzing}
                  >
                    Chọn ảnh khác
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    className="btn--pill capture-btn-cancel"
                    onClick={handleCancelImage}
                    disabled={analyzing}
                    data-testid="cancel-image-btn"
                  >
                    Hủy ảnh
                  </Button>
                </div>
              </div>

              <figure className="capture-preview__frame">
                <img
                  src={selectedFile.previewUrl}
                  alt={`Ảnh xem trước bữa ăn: ${selectedFile.name}`}
                  className="capture-preview__img"
                  onLoad={(e) => {
                    const img = e.currentTarget;
                    if (img.naturalWidth && img.naturalHeight) {
                      setDimensions({ width: img.naturalWidth, height: img.naturalHeight });
                    }
                  }}
                />
              </figure>

              {fileError && (
                <Notice tone="error" title="Chưa đổi được ảnh" data-testid="file-error">
                  {fileError}
                </Notice>
              )}

              <div className="capture-options">
                <div className="field">
                  <span className="field__label">Đây là bữa nào trong ngày?</span>
                  <div className="chips" role="radiogroup" aria-label="Chọn bữa ăn trong ngày">
                    {MEAL_PERIODS.map((period) => {
                      const active = mealPeriod === period.value;
                      return (
                        <button
                          key={period.value}
                          type="button"
                          role="radio"
                          aria-checked={active}
                          className={`chip${active ? ' chip--on' : ''}`}
                          onClick={() => {
                            setMealPeriod(period.value);
                          }}
                          disabled={analyzing}
                        >
                          {period.label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="field">
                  <label htmlFor="cooking-note" className="field__label">
                    Ghi chú cách nấu (không bắt buộc)
                  </label>
                  <input
                    id="cooking-note"
                    type="text"
                    className="input"
                    placeholder="Ví dụ: Cá kho nhạt hơn bình thường, canh không nêm đường…"
                    value={cookingNote}
                    onChange={(e) => setCookingNote(e.target.value)}
                    disabled={analyzing}
                    maxLength={140}
                  />
                </div>
              </div>

              <div className="capture-preview__footer">
                <Button
                  type="button"
                  variant="secondary"
                  className="btn--pill"
                  onClick={handleCancelImage}
                  disabled={analyzing}
                >
                  Hủy ảnh
                </Button>
                <Button
                  type="button"
                  size="lg"
                  className="btn--pill capture-btn-primary"
                  onClick={handleAnalyze}
                  disabled={analyzing}
                >
                  {analyzing ? 'Đang nhận diện món ăn…' : `Nhận diện ${periodLabel.toLowerCase()}`}
                </Button>
              </div>
            </div>
          )}
        </Card>

        <aside className="capture-aside" aria-label="Thông tin hồ sơ và mẹo chọn ảnh">
          <div className="capture-aside__card">
            <div className="capture-aside__block">
              <span className="capture-aside__kicker">Đang kiểm tra cho</span>
              <h2 className="capture-aside__name">
                {activeProfile?.display_name || 'Chưa chọn hồ sơ thành viên'}
              </h2>
              <p className="capture-aside__text">
                {activeProfile
                  ? 'Các gợi ý món ăn sẽ ưu tiên theo sở thích và hạn chế đã lưu trong hồ sơ này.'
                  : 'Bạn có thể tạo hồ sơ cho ông bà để nhận xét món ăn sát với chế độ ăn từng người hơn.'}
              </p>
              <Link to="/gia-dinh" className="capture-aside__link">
                {activeProfile ? 'Chỉnh sửa hồ sơ gia đình' : 'Tạo hồ sơ gia đình'}
              </Link>
            </div>

            <div className="capture-aside__block">
              <h3 className="capture-aside__title">Mẹo chọn ảnh rõ món</h3>
              <ul className="capture-tips">
                <li>Chụp thẳng từ trên xuống hoặc hơi nghiêng để thấy đủ các món trên mâm.</li>
                <li>Chọn nơi có ánh sáng tự nhiên, tránh bóng tay che khuất bát canh hay đĩa rau.</li>
                <li>Nếu chụp nhầm hoặc ảnh bị mờ, bấm “Hủy ảnh” rồi chọn lại tấm khác bất cứ lúc nào.</li>
              </ul>
            </div>

            <div className="capture-aside__block capture-aside__block--soft">
              <p className="capture-aside__privacy">
                Ảnh bạn chọn chỉ hiển thị ngay trên máy để xem trước và kiểm tra bữa ăn, không tự
                chia sẻ ra bên ngoài.
              </p>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
