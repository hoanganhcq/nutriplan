import { Link, Outlet, useNavigate } from 'react-router-dom';
import { Modal, ResourceState } from './Feedback.jsx';
import Icon from './Icon.jsx';
import HomePage from '../features/home/HomePage.jsx';
import { useResource } from '../hooks/useResource.js';
import { service } from '../services/nutriplan.js';

// Keep member-dependent pages (and their requests) unmounted until profiles exist.
export default function RequireMembers() {
  const family = useResource(service.getFamily);
  const navigate = useNavigate();
  const close = () => navigate('/', { replace: true });

  if (family.loading || family.error) return <ResourceState
    loading={family.loading} error={family.error} onRetry={family.refresh} />;
  if (family.data?.length) return <Outlet />;

  return <>
    <div inert="" aria-hidden="true"><HomePage /></div>
    <Modal title="Bạn chưa có thành viên" className="require-members-modal" onClose={close}>
      <div className="require-members__icon" aria-hidden="true"><Icon name="family" size={32} /></div>
      <p>Hãy thêm ít nhất một thành viên trong gia đình để sử dụng chức năng này.</p>
      <div className="require-members__actions">
        <button type="button" className="button button--outline" onClick={close}>Để sau</button>
        <Link className="button button--primary" to="/gia-dinh"><Icon name="plus" size={18} /> Thêm thành viên</Link>
      </div>
    </Modal>
  </>;
}
