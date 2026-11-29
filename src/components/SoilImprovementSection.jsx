import React, { useState, useMemo } from 'react';
import {
  Sprout,
  Droplets,
  Layers,
  ShieldCheck,
  Leaf,
  Mountain,
  ChevronDown,
  ChevronUp,
  TestTube,
  Info,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';

const CATEGORY_META = {
  fertility: { icon: Sprout, key: 'imp_cat_fertility' },
  organic_matter: { icon: Leaf, key: 'imp_cat_organic_matter' },
  moisture: { icon: Droplets, key: 'imp_cat_moisture' },
  drainage: { icon: Layers, key: 'imp_cat_drainage' },
  erosion: { icon: Mountain, key: 'imp_cat_erosion' },
  long_term: { icon: ShieldCheck, key: 'imp_cat_long_term' },
};

function getPriorityStyle(priority) {
  if (priority === 'High') {
    return { background: '#fee2e2', color: '#991b1b', border: '1px solid #fecaca' };
  }
  if (priority === 'Medium') {
    return { background: '#fef3c7', color: '#92400e', border: '1px solid #fde68a' };
  }
  return { background: '#dcfce7', color: '#166534', border: '1px solid #bbf7d0' };
}

function buildRecommendations(soilType, soilTest, t) {
  const recs = [];
  const addedKeys = new Set();

  const pushRec = (id, category, priority, actionKey, whyKey, howKey, extraText = '') => {
    if (addedKeys.has(id)) return;
    addedKeys.add(id);
    recs.push({
      id,
      category,
      priority,
      action: t(actionKey),
      why: t(whyKey),
      how: t(howKey),
      extraText,
    });
  };

  // 1. Personalize from actual soil test readings if available
  if (soilTest) {
    if (soilTest.nitrogen !== null && soilTest.nitrogen !== undefined && soilTest.nitrogen < 100) {
      pushRec(
        'test_low_n',
        'fertility',
        soilTest.nitrogen < 50 ? 'High' : 'Medium',
        'imp_low_n_action',
        'imp_low_n_why',
        'imp_low_n_how',
        `N: ${soilTest.nitrogen} mg/kg`
      );
    }

    if (soilTest.phosphorus !== null && soilTest.phosphorus !== undefined && soilTest.phosphorus < 25) {
      pushRec(
        'test_low_p',
        'fertility',
        soilTest.phosphorus < 15 ? 'High' : 'Medium',
        'imp_low_p_action',
        'imp_low_p_why',
        'imp_low_p_how',
        `P: ${soilTest.phosphorus} mg/kg`
      );
    }

    if (soilTest.potassium !== null && soilTest.potassium !== undefined && soilTest.potassium < 120) {
      pushRec(
        'test_low_k',
        'fertility',
        soilTest.potassium < 80 ? 'High' : 'Medium',
        'imp_low_k_action',
        'imp_low_k_why',
        'imp_low_k_how',
        `K: ${soilTest.potassium} mg/kg`
      );
    }

    if (soilTest.ph !== null && soilTest.ph !== undefined) {
      if (soilTest.ph < 6.0) {
        pushRec(
          'test_acidic_ph',
          'fertility',
          soilTest.ph < 5.5 ? 'High' : 'Medium',
          'imp_acidic_action',
          'imp_acidic_why',
          'imp_acidic_how',
          `pH: ${soilTest.ph}`
        );
      } else if (soilTest.ph > 7.8) {
        pushRec(
          'test_alkaline_ph',
          'fertility',
          soilTest.ph > 8.2 ? 'High' : 'Medium',
          'imp_alkaline_action',
          'imp_alkaline_why',
          'imp_alkaline_how',
          `pH: ${soilTest.ph}`
        );
      }
    }

    if (soilTest.organic_matter !== null && soilTest.organic_matter !== undefined && soilTest.organic_matter < 1.5) {
      pushRec(
        'test_low_om',
        'organic_matter',
        soilTest.organic_matter < 0.75 ? 'High' : 'Medium',
        'imp_low_om_action',
        'imp_low_om_why',
        'imp_low_om_how',
        `OM: ${soilTest.organic_matter}%`
      );
    }

    if (soilTest.moisture !== null && soilTest.moisture !== undefined) {
      if (soilTest.moisture < 15) {
        pushRec(
          'test_low_moisture',
          'moisture',
          'High',
          'imp_low_moisture_action',
          'imp_low_moisture_why',
          'imp_low_moisture_how',
          `${t('moisture')}: ${soilTest.moisture}%`
        );
      } else if (soilTest.moisture > 55) {
        pushRec(
          'test_high_moisture',
          'drainage',
          'High',
          'imp_drainage_action',
          'imp_drainage_why',
          'imp_drainage_how',
          `${t('moisture')}: ${soilTest.moisture}%`
        );
      }
    }
  }

  // 2. Category-specific baseline suggestions (phrased for local conditions)
  const cls = soilType || '';
  if (cls === 'Red_Soil') {
    pushRec('cat_om', 'organic_matter', 'High', 'imp_low_om_action', 'imp_low_om_why', 'imp_low_om_how');
    pushRec('cat_moist', 'moisture', 'Medium', 'imp_low_moisture_action', 'imp_low_moisture_why', 'imp_low_moisture_how');
    pushRec('cat_erosion', 'erosion', 'Medium', 'imp_erosion_action', 'imp_erosion_why', 'imp_erosion_how');
    if (!addedKeys.has('test_acidic_ph')) {
      pushRec('cat_check_ph', 'fertility', 'Low', 'imp_check_acidity_action', 'imp_check_acidity_why', 'imp_check_acidity_how');
    }
  } else if (cls === 'Black_Soil') {
    pushRec('cat_drain', 'drainage', 'High', 'imp_black_drain_action', 'imp_black_drain_why', 'imp_black_drain_how');
    pushRec('cat_om', 'organic_matter', 'Medium', 'imp_low_om_action', 'imp_low_om_why', 'imp_low_om_how');
    pushRec('cat_rot', 'long_term', 'Medium', 'imp_rotation_action', 'imp_rotation_why', 'imp_rotation_how');
  } else if (cls === 'Alluvial_Soil') {
    pushRec('cat_om', 'organic_matter', 'Medium', 'imp_low_om_action', 'imp_low_om_why', 'imp_low_om_how');
    pushRec('cat_rot', 'long_term', 'Medium', 'imp_rotation_action', 'imp_rotation_why', 'imp_rotation_how');
    pushRec('cat_bal', 'fertility', 'Low', 'imp_balanced_fert_action', 'imp_balanced_fert_why', 'imp_balanced_fert_how');
  } else if (cls === 'Arid_Soil') {
    pushRec('cat_moist', 'moisture', 'High', 'imp_low_moisture_action', 'imp_low_moisture_why', 'imp_low_moisture_how');
    pushRec('cat_om', 'organic_matter', 'High', 'imp_low_om_action', 'imp_low_om_why', 'imp_low_om_how');
    pushRec('cat_erosion', 'erosion', 'Medium', 'imp_wind_erosion_action', 'imp_wind_erosion_why', 'imp_wind_erosion_how');
  } else if (cls === 'Laterite_Soil') {
    pushRec('cat_om', 'organic_matter', 'High', 'imp_low_om_action', 'imp_low_om_why', 'imp_low_om_how');
    pushRec('cat_erosion', 'erosion', 'High', 'imp_erosion_action', 'imp_erosion_why', 'imp_erosion_how');
    if (!addedKeys.has('test_acidic_ph') && !addedKeys.has('test_low_p')) {
      pushRec('cat_lat_test', 'fertility', 'Medium', 'imp_check_acidity_action', 'imp_check_acidity_why', 'imp_check_acidity_how');
    }
  } else if (cls === 'Mountain_Soil') {
    pushRec('cat_mtn_erosion', 'erosion', 'High', 'imp_mountain_erosion_action', 'imp_mountain_erosion_why', 'imp_mountain_erosion_how');
    pushRec('cat_om', 'organic_matter', 'Medium', 'imp_low_om_action', 'imp_low_om_why', 'imp_low_om_how');
    pushRec('cat_rot', 'long_term', 'Low', 'imp_rotation_action', 'imp_rotation_why', 'imp_rotation_how');
  } else if (cls === 'Yellow_Soil') {
    pushRec('cat_om', 'organic_matter', 'High', 'imp_low_om_action', 'imp_low_om_why', 'imp_low_om_how');
    pushRec('cat_moist', 'moisture', 'Medium', 'imp_low_moisture_action', 'imp_low_moisture_why', 'imp_low_moisture_how');
    pushRec('cat_erosion', 'erosion', 'Medium', 'imp_erosion_action', 'imp_erosion_why', 'imp_erosion_how');
    pushRec('cat_bal', 'fertility', 'Low', 'imp_balanced_fert_action', 'imp_balanced_fert_why', 'imp_balanced_fert_how');
  } else {
    pushRec('cat_om', 'organic_matter', 'Medium', 'imp_low_om_action', 'imp_low_om_why', 'imp_low_om_how');
    pushRec('cat_rot', 'long_term', 'Low', 'imp_rotation_action', 'imp_rotation_why', 'imp_rotation_how');
  }

  // Always ensure long-term soil health tip is included
  if (!recs.some((r) => r.category === 'long_term')) {
    pushRec('cat_long_term', 'long_term', 'Low', 'imp_rotation_action', 'imp_rotation_why', 'imp_rotation_how');
  }

  const priorityOrder = { High: 0, Medium: 1, Low: 2 };
  recs.sort((a, b) => priorityOrder[a.priority] - priorityOrder[b.priority]);
  return recs;
}

export default function SoilImprovementSection({ soilType, soilTest }) {
  const { t } = useLanguage();
  const [expandedIds, setExpandedIds] = useState({});

  const recommendations = useMemo(
    () => buildRecommendations(soilType, soilTest, t),
    [soilType, soilTest, t]
  );

  const toggleExpand = (id, defaultExpanded) => {
    setExpandedIds((prev) => ({
      ...prev,
      [id]: prev[id] !== undefined ? !prev[id] : !defaultExpanded,
    }));
  };

  return (
    <div
      className="soil-improvement-section"
      style={{
        marginTop: 16,
        marginBottom: 16,
        padding: 16,
        borderRadius: 12,
        background: '#f0fdf4',
        border: '1px solid #bbf7d0',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
        <h4 style={{ margin: 0, color: '#166534', display: 'flex', alignItems: 'center', gap: 8, fontSize: 16 }}>
          <Sprout size={18} />
          {t('how_to_improve_soil')}
        </h4>
        <span
          style={{
            fontSize: 11,
            fontWeight: 600,
            padding: '3px 9px',
            borderRadius: 999,
            background: soilTest ? '#dcfce7' : '#e0f2fe',
            color: soilTest ? '#166534' : '#0369a1',
            display: 'inline-flex',
            alignItems: 'center',
            gap: 4,
          }}
        >
          {soilTest ? <TestTube size={12} /> : <Info size={12} />}
          {soilTest
            ? `${t('imp_personalized_badge')} (#${soilTest.id})`
            : t('imp_general_badge')}
        </span>
      </div>

      <p style={{ fontSize: 12, color: '#475569', margin: '0 0 12px', lineHeight: 1.45 }}>
        {soilTest ? t('imp_personalized_note') : t('imp_general_note')}
      </p>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 10 }}>
        {recommendations.map((rec) => {
          const catMeta = CATEGORY_META[rec.category] || CATEGORY_META.long_term;
          const IconComp = catMeta.icon;
          const defaultExpanded = rec.priority === 'High';
          const isExpanded = expandedIds[rec.id] !== undefined ? expandedIds[rec.id] : defaultExpanded;
          const priStyle = getPriorityStyle(rec.priority);

          return (
            <div
              key={rec.id}
              onClick={() => toggleExpand(rec.id, defaultExpanded)}
              style={{
                background: '#ffffff',
                border: '1px solid #dcfce7',
                borderRadius: 10,
                padding: 12,
                cursor: 'pointer',
                transition: 'box-shadow 0.15s ease',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, marginBottom: 6 }}>
                <span style={{ fontSize: 11, fontWeight: 600, color: '#15803d', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                  <IconComp size={13} />
                  {t(catMeta.key)}
                </span>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  {rec.extraText && (
                    <span style={{ fontSize: 11, color: '#475569', background: '#f1f5f9', padding: '1px 6px', borderRadius: 4 }}>
                      {rec.extraText}
                    </span>
                  )}
                  <span style={{ fontSize: 11, fontWeight: 700, padding: '2px 7px', borderRadius: 999, ...priStyle }}>
                    {t(`priority_${rec.priority.toLowerCase()}`)}
                  </span>
                  {isExpanded ? <ChevronUp size={14} color="#64748b" /> : <ChevronDown size={14} color="#64748b" />}
                </div>
              </div>

              <div style={{ fontSize: 13, fontWeight: 600, color: '#1e293b', lineHeight: 1.4 }}>
                {rec.action}
              </div>

              {isExpanded && (
                <div style={{ marginTop: 8, paddingTop: 8, borderTop: '1px dashed #e2e8f0', fontSize: 12, color: '#334155', lineHeight: 1.5 }}>
                  <div style={{ marginBottom: 4 }}>
                    <strong>{t('imp_why_it_helps')}:</strong> {rec.why}
                  </div>
                  <div>
                    <strong>{t('imp_how_to_do_it')}:</strong> {rec.how}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
