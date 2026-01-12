const { createApp, ref, computed, onMounted } = Vue;

createApp({
    setup() {
        const satName = ref('ISS (ZARYA)');
        const loading = ref(false);
        const statusMessage = ref('待機中...');
        const statusType = ref('secondary'); 
        const position = ref(null);
        
        let map = null;
        let marker = null;
        let orbitPolyline = null;
        let timer = null;

        onMounted(() => {
            map = L.map('map', { zoomControl: false }).setView([35.0, 135.0], 3);
            
            // 【変更】地図タイルを標準的な明るいもの（OpenStreetMap）に戻しました
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '&copy; OpenStreetMap contributors',
                maxZoom: 19
            }).addTo(map);

            // 衛星アイコン（赤丸）
            const icon = L.divIcon({
                className: 'custom-icon',
                html: '<div style="background:red; width:14px; height:14px; border-radius:50%; border:2px solid white; box-shadow:0 0 5px black;"></div>',
                iconSize: [14, 14],
                iconAnchor: [7, 7]
            });
            marker = L.marker([0, 0], { icon: icon }).addTo(map);
        });

        const statusClass = computed(() => {
            return `alert-${statusType.value} py-2 mb-0`;
        });

        const startTracking = async () => {
            if (timer) clearInterval(timer);
            
            loading.value = true;
            statusMessage.value = "検索中...";
            statusType.value = "info";
            position.value = null;

            try {
                const posRes = await axios.get(`/api/position/${encodeURIComponent(satName.value)}`);
                const data = posRes.data;

                position.value = data;
                statusMessage.value = `追跡中: ${data.name}`;
                statusType.value = "success"; // 緑色
                
                updateMap(data);
                fetchOrbit(satName.value);

                timer = setInterval(async () => {
                    try {
                        const updateRes = await axios.get(`/api/position/${encodeURIComponent(satName.value)}`);
                        position.value = updateRes.data;
                        updateMap(updateRes.data);
                    } catch (e) {
                        console.error(e);
                    }
                }, 1000);

            } catch (error) {
                console.error(error);
                statusMessage.value = "衛星が見つかりません";
                statusType.value = "danger"; // 赤色
            } finally {
                loading.value = false;
            }
        };

        const fetchOrbit = async (name) => {
            try {
                const res = await axios.get(`/api/orbit/${encodeURIComponent(name)}`);
                if (res.data.orbit) {
                    if (orbitPolyline) map.removeLayer(orbitPolyline);
                    orbitPolyline = L.polyline(res.data.orbit, {
                        color: 'blue', // 青い線
                        weight: 3,
                        opacity: 0.6,
                        dashArray: '5, 10'
                    }).addTo(map);
                }
            } catch (e) {
                console.error("Orbit fetch failed", e);
            }
        };

        const updateMap = (data) => {
            const lat = data.latitude;
            const lon = data.longitude;
            marker.setLatLng([lat, lon]);
            map.panTo([lat, lon]);
        };

        return {
            satName, loading, statusMessage, statusClass, position, startTracking
        };
    }
}).mount('#app');