import { useState, useEffect, useMemo } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import StatCard from '../components/StatCard';
import { useLanguage } from '../context/useLanguage';
import { useAuth } from '../context/useAuth';
import { saveOfflineUserData, loadOfflineUserData } from '../utils/offlineCache';
import api from '../api/axios';

const DEFICIENCY_CAT_KEYS = {
  'No major nutrient deficiency': 'nd_cat_none',
  'Nitrogen deficiency': 'nd_cat_nitrogen',
  'Phosphorus deficiency': 'nd_cat_phosphorus',
  'Potassium deficiency': 'nd_cat_potassium',
  'Multiple nutrient deficiencies': 'nd_cat_multiple',
};

function Dashboard() {
  const { language, t } = useLanguage();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [stats, setStats] = useState({
    total_tests: 0,
    healthy_count: 0,
    attention_count: 0,
    poor_count: 0,
  });
  const [recentTests, setRecentTests] = useState([]);
  const [advisories, setAdvisories] = useState([]);
  const [farmsMap, setFarmsMap] = useState({});
  const [loading, setLoading] = useState(true);
  const [offlineNotice, setOfflineNotice] = useState(false);

  useEffect(() => {
    let isMounted = true;

    async function loadData() {
      try {
        const [statsRes, testsRes, farmsRes, advRes] = await Promise.allSettled([
          api.get('/api/soil-tests/stats'),
          api.get('/api/soil-tests'),
          api.get('/api/farms'),
          api.get('/api/advisory'),
        ]);

        if (!isMounted) return;

        const allNetworkFailed = [statsRes, testsRes, farmsRes, advRes].every(
          (r) => r.status === 'rejected' && !r.reason?.response
        );

        if (allNetworkFailed && user?.id) {
          const cached = loadOfflineUserData(user.id, `dashboard_${language}`);
          if (cached?.data) {
            setStats(cached.data.stats || { total_tests: 0, healthy_count: 0, attention_count: 0, poor_count: 0 });
            setRecentTests(cached.data.recentTests || []);
            setFarmsMap(cached.data.farmsMap || {});
            setAdvisories(cached.data.advisories || []);
            setOfflineNotice(true);
            return;
          }
        }

        let nextStats = { total_tests: 0, healthy_count: 0, attention_count: 0, poor_count: 0 };
        if (statsRes.status === 'fulfilled') {
          nextStats = statsRes.value.data;
          setStats(nextStats);
        }

        const farmLookup = {};
        if (farmsRes.status === 'fulfilled' && Array.isArray(farmsRes.value.data)) {
          farmsRes.value.data.forEach((f) => {
            farmLookup[f.id] = f.farm_name + (f.field_name ? ` - ${f.field_name}` : '');
          });
          setFarmsMap(farmLookup);
        }

        let nextRecent = [];
        if (testsRes.status === 'fulfilled' && Array.isArray(testsRes.value.data)) {
          const sorted = [...testsRes.value.data].sort(
            (a, b) => new Date(b.tested_at) - new Date(a.tested_at)
          );
          nextRecent = sorted.slice(0, 5);
          setRecentTests(nextRecent);
        }

        let nextAdv = [];
        if (advRes.status === 'fulfilled' && Array.isArray(advRes.value.data)) {
          nextAdv = advRes.value.data;
          setAdvisories(nextAdv);
        }

        if (user?.id) {
          saveOfflineUserData(user.id, `dashboard_${language}`, {
            stats: nextStats,
            recentTests: nextRecent,
            farmsMap: farmLookup,
            advisories: nextAdv,
          });
        }
        setOfflineNotice(false);
      } catch (err) {
        console.error('Failed to load dashboard data', err);
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    loadData();

    return () => {
      isMounted = false;
    };
  }, [user?.id, language]);

  const getLocalizedDeficiencyCategory = (cat) => {
    const key = DEFICIENCY_CAT_KEYS[cat];
    return key ? t(key) : cat;
  };

  // Build real, user-specific recommendations from stored advisories & latest test ML predictions
  const liveRecommendations = useMemo(() => {
    const recs = [];

    if (advisories.length > 0) {
      const latestAdv = advisories[0];
      const plan = latestAdv?.report_data?.soil_improvement_plan || [];
      plan.slice(0, 3).forEach((item, idx) => {
        recs.push({
          id: `adv-${latestAdv.id}-${idx}`,
          priority: latestAdv.overall_status === 'Poor' ? 'High' : 'Medium',
          title: item.problem,
          description: item.what_to_do,
          source: latestAdv.farm_name
            ? `${t('crop_advisory')} • ${latestAdv.farm_name}`
            : t('crop_advisory'),
        });
      });
    }

    if (recs.length === 0 && recentTests.length > 0) {
      const latestTest = recentTests[0];
      const actions = latestTest?.nutrient_deficiency?.recommended_actions || [];
      const farmLabel =
        farmsMap[latestTest.farm_id] ||
        (latestTest.farm_id ? `${t('field')} #${latestTest.farm_id}` : t('no_farm_selected'));

      actions.slice(0, 3).forEach((act, idx) => {
        recs.push({
          id: `test-${latestTest.id}-${idx}`,
          priority:
            latestTest.status === 'Poor'
              ? 'High'
              : latestTest.status === 'Needs Attention'
              ? 'Medium'
              : 'Low',
          title:
            (latestTest.nutrient_deficiency?.predicted_category &&
              (DEFICIENCY_CAT_KEYS[latestTest.nutrient_deficiency.predicted_category]
                ? t(DEFICIENCY_CAT_KEYS[latestTest.nutrient_deficiency.predicted_category])
                : latestTest.nutrient_deficiency.predicted_category)) ||
            t('recommendations'),
          description: act,
          source: `${t('soil_test')} • ${farmLabel}`,
        });
      });
    }

    return recs;
  }, [advisories, recentTests, farmsMap, t]);

  const statItems = [
    {
      id: 1,
      title: t('total_soil_tests'),
      value: loading ? '...' : stats.total_tests.toString(),
      description: t('across_all_fields'),
    },
    {
      id: 2,
      title: t('healthy_soil'),
      value: loading ? '...' : stats.healthy_count.toString(),
      description:
        stats.total_tests > 0
          ? `${Math.round((stats.healthy_count / stats.total_tests) * 100)}% ${t('of_total_samples')}`
          : `0% ${t('of_total_samples')}`,
    },
    {
      id: 3,
      title: t('needs_attention'),
      value: loading ? '...' : stats.attention_count.toString(),
      description: t('require_improvement'),
    },
    {
      id: 4,
      title: t('poor_soil'),
      value: loading ? '...' : stats.poor_count.toString(),
      description: t('critical_conditions'),
    },
  ];

  const getStatusClass = (status) => {
    switch (status?.toLowerCase()) {
      case 'healthy':
        return 'healthy';
      case 'needs attention':
        return 'needs-attention';
      case 'poor':
        return 'poor';
      default:
        return '';
    }
  };

  return (
    <div className="dashboard-content">
      {offlineNotice && (
        <div className="pwa-offline-banner" role="status">
          {t('pwa_offline_cached_notice')}
        </div>
      )}
      <div className="welcome-section">
        <div>
          <h1>{t('dashboard')}</h1>
          <p>
            {t('welcome_back')}, {user?.full_name || t('farmer_fallback')}! {t('monitor_soil')}
          </p>
        </div>

        <div className="welcome-actions">
          <button className="upload-btn" onClick={() => navigate('/soil-test')}>
            + {t('add_soil_test')}
          </button>
          <button className="secondary-btn" onClick={() => navigate('/upload')}>
            {t('upload_image')}
          </button>
        </div>
      </div>

      <section className="stats-grid">
        {statItems.map((stat) => (
          <StatCard
            key={stat.id}
            title={stat.title}
            value={stat.value}
            description={stat.description}
          />
        ))}
      </section>

      <section className="nd-dashboard-banner">
        <div>
          <strong>{t('nd_dashboard_title')}</strong>
          <p style={{ margin: '4px 0 0', fontSize: '0.88rem', color: '#475569' }}>
            {recentTests.length > 0 && recentTests[0]?.nutrient_deficiency
              ? `${t('nd_latest_status')}: ${getLocalizedDeficiencyCategory(
                  recentTests[0].nutrient_deficiency.predicted_category
                )} (${
                  recentTests.filter(
                    (rt) =>
                      rt.nutrient_deficiency &&
                      rt.nutrient_deficiency.predicted_category !== 'No major nutrient deficiency'
                  ).length
                }/${recentTests.length} ${t('nd_recent_with_deficiency')})`
              : t('nd_dashboard_desc')}
          </p>
        </div>
        <button className="primary-btn inline-btn" onClick={() => navigate('/soil-test')}>
          {t('predict_nutrient_deficiency')}
        </button>
      </section>

      <section className="content-section">
        <div className="section-heading">
          <h2>{t('recent_analysis')}</h2>
          <Link to="/history">{t('view_all')}</Link>
        </div>

        <div className="table-container">
          {loading ? (
            <div className="loading-state">
              <div className="spinner"></div>
              <p>{t('loading')}</p>
            </div>
          ) : recentTests.length === 0 ? (
            <div className="empty-state">
              <p>{t('no_tests')}</p>
              <button className="primary-btn inline-btn" onClick={() => navigate('/soil-test')}>
                + {t('add_soil_test')}
              </button>
            </div>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>{t('field')}</th>
                  <th>{t('date')}</th>
                  <th>{t('ph_level')}</th>
                  <th>{t('nitrogen')} ({t('mg_kg')})</th>
                  <th>{t('phosphorus')} ({t('mg_kg')})</th>
                  <th>{t('potassium')} ({t('mg_kg')})</th>
                  <th>{t('status')}</th>
                </tr>
              </thead>
              <tbody>
                {recentTests.map((item) => (
                  <tr key={item.id}>
                    <td>
                      {farmsMap[item.farm_id] ||
                        (item.farm_id ? `${t('farm_item_prefix')} #${item.farm_id}` : t('no_farm_selected'))}
                    </td>
                    <td>{new Date(item.tested_at).toLocaleDateString()}</td>
                    <td>{item.ph}</td>
                    <td>{item.nitrogen}</td>
                    <td>{item.phosphorus}</td>
                    <td>{item.potassium}</td>
                    <td>
                      <span className={`status ${getStatusClass(item.status)}`}>
                        {t(item.status.toLowerCase().replace(' ', '_')) || item.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      <section className="content-section">
        <div className="section-heading">
          <h2>{t('recommendations')}</h2>
          <Link to="/crop-advisory">{t('crop_advisory')}</Link>
        </div>

        {loading ? (
          <div className="loading-state">
            <div className="spinner"></div>
            <p>{t('loading')}</p>
          </div>
        ) : liveRecommendations.length === 0 ? (
          <div className="empty-state">
            <p>{t('dashboard_no_recommendations')}</p>
            <button className="primary-btn inline-btn" onClick={() => navigate('/crop-advisory')}>
              {t('crop_advisory')}
            </button>
          </div>
        ) : (
          <div className="recommendation-grid">
            {liveRecommendations.map((item) => (
              <div className="recommendation-card" key={item.id}>
                <span className={`priority ${item.priority.toLowerCase()}`}>
                  {t(`priority_${item.priority.toLowerCase()}`) || item.priority}
                </span>
                <h3>{item.title}</h3>
                <p>{item.description}</p>
                {item.source && (
                  <small style={{ display: 'block', marginTop: 8, color: '#64748b' }}>
                    {item.source}
                  </small>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

export default Dashboard;
