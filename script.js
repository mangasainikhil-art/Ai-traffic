document.addEventListener('DOMContentLoaded', () => {
  if (window.lucide) lucide.createIcons();

  if ('serviceWorker' in navigator && window.location.protocol !== 'file:') {
    navigator.serviceWorker.register('sw.js').catch(() => {});
  }

  const mapWrap = document.querySelector('.map-wrap');
  const loadGoogleMap = async () => {
    if (window.location.protocol === 'file:') return;
    try {
      const response = await fetch('/api/config');
      const { google_maps_api_key: apiKey } = await response.json();
      if (!apiKey) {
        mapWrap.classList.add('google-map-unconfigured');
        return;
      }
      window.initFlowstateMap = () => {
        const center = { lat: 12.9716, lng: 77.5946 };
        const map = new google.maps.Map(document.getElementById('googleMap'), { center, zoom: 13, mapTypeControl: false, streetViewControl: false, fullscreenControl: false });
        new google.maps.TrafficLayer().setMap(map);
        new google.maps.Marker({ map, position: center, title: 'Flowstate operations center' });
        mapWrap.classList.add('has-google-map');
      };
      const mapsScript = document.createElement('script');
      mapsScript.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(apiKey)}&loading=async&callback=initFlowstateMap`;
      mapsScript.async = true;
      mapsScript.defer = true;
      document.head.appendChild(mapsScript);
    } catch (error) {
      mapWrap.classList.add('google-map-unconfigured');
    }
  };
  loadGoogleMap();

  const toast = document.getElementById('toast');
  const metricValues = document.querySelectorAll('.metric-value');
  const syncDashboard = async () => {
    if (window.location.protocol === 'file:') return;
    try {
      const response = await fetch('/api/dashboard');
      if (!response.ok) throw new Error('Dashboard API unavailable');
      const data = await response.json();
      metricValues[0].innerHTML = `${data.network_health}<span class="metric-unit">%</span>`;
      metricValues[1].textContent = Number(data.active_vehicles).toLocaleString();
      metricValues[2].innerHTML = `${data.avg_speed}<span class="metric-unit"> km/h</span>`;
    } catch (error) {
      // Keep the seeded demo values when the frontend is opened directly.
    }
  };
  syncDashboard();
  setInterval(syncDashboard, 30000);
  const showToast = (message) => {
    toast.querySelector('span').textContent = message;
    toast.classList.add('show');
    setTimeout(() => toast.classList.remove('show'), 2600);
  };

  document.querySelectorAll('.nav-item[data-view]').forEach((item) => {
    item.addEventListener('click', () => {
      document.querySelectorAll('.nav-item[data-view]').forEach((nav) => nav.classList.remove('active'));
      item.classList.add('active');
      showToast(`${item.querySelector('span')?.textContent || 'View'} selected`);
    });
  });

  document.getElementById('refreshBtn').addEventListener('click', (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.innerHTML = '<i data-lucide="loader-circle"></i>Syncing…';
    lucide.createIcons();
    setTimeout(() => {
      syncDashboard();
      button.disabled = false;
      button.innerHTML = '<i data-lucide="refresh-cw"></i>Refresh data';
      lucide.createIcons();
      showToast('Data refreshed successfully');
    }, 900);
  });

  document.getElementById('controlBtn').addEventListener('click', async () => {
    showToast('Generating operator briefing…');
    try {
      const response = await fetch('/api/ai/operator-summary', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ network_health: Number(metricValues[0].textContent.replace(/\D/g, '')), detected_incidents: 3 }) });
      const data = await response.json();
      showToast(data.summary || 'Operator briefing ready');
    } catch (error) {
      showToast('Control room is ready');
    }
  });
  document.getElementById('signalsBtn').addEventListener('click', () => showToast('Showing all 24 monitored signals'));
  document.querySelectorAll('.map-pin').forEach((pin) => pin.addEventListener('click', () => showToast(pin.getAttribute('aria-label'))));
  document.querySelectorAll('.map-control').forEach((control) => control.addEventListener('click', () => showToast('Map view updated')));

  const toggle = document.getElementById('adaptiveToggle');
  toggle.addEventListener('change', () => showToast(toggle.checked ? 'Adaptive timing enabled' : 'Adaptive timing paused'));
});
