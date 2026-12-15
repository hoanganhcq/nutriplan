/**
 * homeApi – lớp dịch vụ cho Trang chủ (/).
 * Đọc dữ liệu thành viên mẫu và thông tin hướng dẫn qua mocks/.
 */
import { homeMock } from '../mocks/homeMock.js';

export const homeApi = {
  getHomeOverview: () => homeMock.getHomeOverview(),
};
