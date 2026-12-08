const OFFLINE_PREFIX = 'agrinex_offline_v1_';

export function saveOfflineUserData(userId, bucket, data) {
  if (!userId || !bucket) return;
  try {
    const key = `${OFFLINE_PREFIX}${userId}_${bucket}`;
    const payload = {
      savedAt: new Date().toISOString(),
      data,
    };
    localStorage.setItem(key, JSON.stringify(payload));
  } catch {
    // Ignore quota errors on constrained devices
  }
}

export function loadOfflineUserData(userId, bucket) {
  if (!userId || !bucket) return null;
  try {
    const key = `${OFFLINE_PREFIX}${userId}_${bucket}`;
    const raw = localStorage.getItem(key);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? parsed : null;
  } catch {
    return null;
  }
}

export function clearAllOfflineUserCaches() {
  try {
    const keysToRemove = [];
    for (let i = 0; i < localStorage.length; i += 1) {
      const k = localStorage.key(i);
      if (k && k.startsWith(OFFLINE_PREFIX)) {
        keysToRemove.push(k);
      }
    }
    keysToRemove.forEach((k) => localStorage.removeItem(k));
  } catch {
    // Ignore storage access errors
  }

  if (typeof navigator !== 'undefined' && navigator.serviceWorker?.controller) {
    navigator.serviceWorker.controller.postMessage({ type: 'CLEAR_USER_CACHES' });
  }
}
