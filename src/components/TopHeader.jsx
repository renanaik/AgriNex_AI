import { useEffect, useState } from 'react';
import { Menu, Bell, Globe, WifiOff, Download } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useLanguage } from '../context/useLanguage';
import { useAuth } from '../context/useAuth';

function TopHeader({ onToggleSidebar }) {
  const { language, switchLanguage, t } = useLanguage();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [isOnline, setIsOnline] = useState(() =>
    typeof navigator !== 'undefined' ? navigator.onLine : true
  );
  const [installPrompt, setInstallPrompt] = useState(null);

  useEffect(() => {
    const goOnline = () => setIsOnline(true);
    const goOffline = () => setIsOnline(false);
    const onBeforeInstall = (e) => {
      e.preventDefault();
      setInstallPrompt(e);
    };
    const onInstalled = () => setInstallPrompt(null);

    window.addEventListener('online', goOnline);
    window.addEventListener('offline', goOffline);
    window.addEventListener('beforeinstallprompt', onBeforeInstall);
    window.addEventListener('appinstalled', onInstalled);

    return () => {
      window.removeEventListener('online', goOnline);
      window.removeEventListener('offline', goOffline);
      window.removeEventListener('beforeinstallprompt', onBeforeInstall);
      window.removeEventListener('appinstalled', onInstalled);
    };
  }, []);

  const handleInstallClick = async () => {
    if (!installPrompt) return;
    try {
      await installPrompt.prompt();
      await installPrompt.userChoice;
    } finally {
      setInstallPrompt(null);
    }
  };

  return (
    <header className="top-header">
      <div className="top-header-left">
        <button
          className="menu-toggle-btn"
          onClick={onToggleSidebar}
          aria-label={t('aria_toggle_menu')}
        >
          <Menu size={22} />
        </button>

        {!isOnline && (
          <span className="pwa-offline-pill" role="status">
            <WifiOff size={14} /> {t('pwa_offline_badge')}
          </span>
        )}
      </div>

      <div className="top-header-right">
        {installPrompt && (
          <button
            type="button"
            className="secondary-btn inline-btn pwa-install-btn"
            onClick={handleInstallClick}
          >
            <Download size={14} /> {t('pwa_install_app')}
          </button>
        )}

        <div className="lang-switcher">
          <Globe size={18} className="lang-icon" />
          <select
            value={language}
            onChange={(e) => switchLanguage(e.target.value)}
            className="lang-select"
            aria-label={t('aria_select_language')}
          >
            <option value="en">English</option>
            <option value="gu">ગુજરાતી</option>
            <option value="hi">हिन्दी</option>
            <option value="kn">ಕನ್ನಡ</option>
          </select>
        </div>

        <button className="icon-btn" aria-label={t('notifications')} title={t('notifications')}>
          <Bell size={20} />
        </button>

        <div
          className="profile-badge"
          onClick={() => navigate('/profile')}
          title={user?.full_name || t('profile_label')}
        >
          {user?.full_name ? user.full_name.charAt(0).toUpperCase() : 'F'}
        </div>
      </div>
    </header>
  );
}

export default TopHeader;
