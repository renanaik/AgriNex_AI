import { useNavigate } from 'react-router-dom';
import { FlaskConical, TestTube, Upload, History, ArrowRight } from 'lucide-react';
import { useLanguage } from '../context/useLanguage';

function AnalyzeSoil() {
  const { t } = useLanguage();
  const navigate = useNavigate();

  const actionCards = [
    {
      id: 'test',
      title: t('soil_test'),
      description: t('analyze_desc_test'),
      icon: TestTube,
      to: '/soil-test',
      btnText: '+ ' + t('add_soil_test'),
    },
    {
      id: 'upload',
      title: t('upload_image'),
      description: t('analyze_desc_upload'),
      icon: Upload,
      to: '/upload',
      btnText: t('upload_image'),
    },
    {
      id: 'history',
      title: t('soil_history'),
      description: t('analyze_desc_history'),
      icon: History,
      to: '/history',
      btnText: t('view_all') + ' ' + t('soil_history'),
    },
  ];

  return (
    <div className="page-container">
      <div className="page-header">
        <div className="page-title-group">
          <FlaskConical size={26} className="title-icon" />
          <div>
            <h1>{t('analyze_soil')}</h1>
            <p className="subtitle">{t('monitor_soil')}</p>
          </div>
        </div>
      </div>

      <div className="action-cards-grid">
        {actionCards.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.id} className="hub-card" onClick={() => navigate(card.to)}>
              <div className="hub-card-icon-wrapper">
                <Icon size={28} className="hub-card-icon" />
              </div>
              <h3 className="hub-card-title">{card.title}</h3>
              <p className="hub-card-desc">{card.description}</p>
              <button
                className="primary-btn inline-btn hub-card-btn"
                onClick={(e) => {
                  e.stopPropagation();
                  navigate(card.to);
                }}
              >
                <span>{card.btnText}</span> <ArrowRight size={16} />
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default AnalyzeSoil;

