import { useState, useEffect } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { AlertCircle, CheckCircle, Search, Activity, ShieldAlert } from 'lucide-react';

export default function App() {
  const [transactions, setTransactions] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [stats, setStats] = useState({ total: 0, fraud: 0 });
  const [chartData, setChartData] = useState([]);
  const [searchUser, setSearchUser] = useState('');
  const [userDetails, setUserDetails] = useState(null);
  const [searchError, setSearchError] = useState('');
  const [connected, setConnected] = useState(true);

  useEffect(() => {
    // Panel açılmadan önceki işlemler de toplamlara eklenir
    let active = true;
    fetch('/api/stats')
      .then((response) => (response.ok ? response.json() : Promise.reject(response.status)))
      .then(({ approved, fraud }) => {
        if (active) setStats((prev) => ({ total: prev.total + approved + fraud, fraud: prev.fraud + fraud }));
      })
      .catch((error) => console.error('İstatistikler alınamadı', error));

    const eventSource = new EventSource('/api/stream');
    eventSource.onopen = () => setConnected(true);
    eventSource.onerror = () => setConnected(false);

    eventSource.onmessage = (event) => {
      const data = JSON.parse(event.data);
      const now = new Date().toLocaleTimeString('tr-TR');

      setTransactions((prev) => [data, ...prev].slice(0, 20));

      setStats((prev) => ({
        total: prev.total + 1,
        fraud: data.is_fraud ? prev.fraud + 1 : prev.fraud,
      }));

      setChartData((prev) => {
        const newData = [...prev, { time: now, amount: data.amount }];
        return newData.slice(-10);
      });

      if (data.is_fraud) {
        setAlerts((prev) => [{ ...data, time: now }, ...prev].slice(0, 5));
      }
    };

    return () => {
      active = false;
      eventSource.close();
    };
  }, []);

  const handleSearch = async (event) => {
    event.preventDefault();
    const user = searchUser.trim();
    if (!user) return;
    setSearchError('');
    setUserDetails(null);
    try {
      const response = await fetch(`/api/user/${encodeURIComponent(user)}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setUserDetails(await response.json());
    } catch (error) {
      console.error('Kullanıcı geçmişi alınamadı', error);
      setSearchError('Kullanıcı geçmişi alınamadı, lütfen tekrar deneyin.');
    }
  };

  return (
    <div className="min-h-screen bg-gray-900 text-white p-6 font-sans">
      <header className="mb-8 flex justify-between items-center border-b border-gray-700 pb-4">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <ShieldAlert className="text-red-500" size={32} />
            Gerçek Zamanlı Fraud Tespit
          </h1>
          <p className="text-gray-400 mt-1">E-Ticaret Anomali İzleme Paneli</p>
          {!connected && <p role="alert" className="text-amber-400 text-sm mt-1">Canlı bağlantı kesildi, yeniden deneniyor...</p>}
        </div>
        <div className="flex gap-4">
          <div className="bg-gray-800 p-4 rounded-lg text-center border border-gray-700">
            <p className="text-sm text-gray-400">Toplam İşlem</p>
            <p className="text-2xl font-bold text-blue-400">{stats.total}</p>
          </div>
          <div className="bg-gray-800 p-4 rounded-lg text-center border border-red-900/50 relative overflow-hidden">
            <p className="text-sm text-gray-400">Şüpheli (Fraud)</p>
            <p className="text-2xl font-bold text-red-500">{stats.fraud}</p>
            {alerts.length > 0 && <div className="absolute top-0 right-0 w-3 h-3 bg-red-500 rounded-full animate-ping m-2"></div>}
          </div>
        </div>
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        {/* SOL PANEL: Canlı Akış ve Grafikler */}
        <div className="lg:col-span-2 space-y-6">
          {/* Grafik Alanı */}
          <div className="bg-gray-800 p-6 rounded-xl border border-gray-700">
            <h2 className="text-xl font-semibold mb-4 flex items-center gap-2">
              <Activity className="text-blue-400" /> İşlem Hacmi (Canlı)
            </h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                  <XAxis dataKey="time" stroke="#9CA3AF" />
                  <YAxis stroke="#9CA3AF" />
                  <Tooltip contentStyle={{ backgroundColor: '#1F2937', border: 'none' }} />
                  <Line type="monotone" dataKey="amount" stroke="#3B82F6" strokeWidth={3} dot={false} isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Canlı Akış Listesi */}
          <div className="bg-gray-800 p-6 rounded-xl border border-gray-700">
            <h2 className="text-xl font-semibold mb-4">Canlı İşlem Akışı</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left">
                <thead>
                  <tr className="border-b border-gray-700 text-gray-400">
                    <th className="py-2">Kullanıcı</th>
                    <th className="py-2">Tutar</th>
                    <th className="py-2">Lokasyon</th>
                    <th className="py-2">Durum</th>
                  </tr>
                </thead>
                <tbody>
                  {transactions.map((tx, idx) => (
                    <tr key={idx} className={`border-b border-gray-700/50 ${tx.is_fraud ? 'bg-red-900/20' : ''}`}>
                      <td className="py-3 font-mono">{tx.user_id}</td>
                      <td className="py-3 font-bold">{tx.amount} ₺</td>
                      <td className="py-3">{tx.location}</td>
                      <td className="py-3">
                        {tx.is_fraud ? (
                          <span className="flex items-center gap-1 text-red-400 text-sm"><AlertCircle size={16}/> Fraud</span>
                        ) : (
                          <span className="flex items-center gap-1 text-green-400 text-sm"><CheckCircle size={16}/> Onaylandı</span>
                        )}
                      </td>
                    </tr>
                  ))}
                  {transactions.length === 0 && (
                    <tr><td colSpan="4" className="py-4 text-center text-gray-500">İşlem bekleniyor...</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* SAĞ PANEL: Uyarılar ve Arama */}
        <div className="space-y-6">
          {/* Anlık Uyarı Paneli */}
          <div className="bg-gray-800 p-6 rounded-xl border border-red-900/50 shadow-[0_0_15px_rgba(239,68,68,0.1)]">
            <h2 className="text-xl font-semibold mb-4 text-red-400 flex items-center gap-2">
              <AlertCircle /> Anormal İşlem Uyarıları
            </h2>
            <div className="space-y-3">
              {alerts.map((alert, idx) => (
                <div key={idx} className="p-3 bg-red-900/30 border border-red-800/50 rounded-lg animate-pulse">
                  <div className="flex justify-between text-sm">
                    <span className="font-bold text-red-300">{alert.user_id}</span>
                    <span className="text-gray-400">{alert.time}</span>
                  </div>
                  <p className="text-red-200 mt-1 text-sm">{alert.reasons.join(' ')}</p>
                </div>
              ))}
              {alerts.length === 0 && <p className="text-gray-500 text-sm">Şu an için anomali tespiti yok.</p>}
            </div>
          </div>

          {/* Kullanıcı Arama Paneli */}
          <div className="bg-gray-800 p-6 rounded-xl border border-gray-700">
            <h2 className="text-xl font-semibold mb-4">Kullanıcı Geçmişi Analizi</h2>
            <form onSubmit={handleSearch} className="flex gap-2 mb-4">
              <input
                type="text"
                placeholder="User ID (Örn: user_1)"
                aria-label="Kullanıcı ID"
                className="w-full bg-gray-900 border border-gray-600 rounded-lg px-4 py-2 focus:outline-none focus:border-blue-500 text-white"
                value={searchUser}
                onChange={(e) => setSearchUser(e.target.value)}
              />
              <button type="submit" aria-label="Ara" className="bg-blue-600 hover:bg-blue-700 p-2 rounded-lg transition-colors">
                <Search size={24} />
              </button>
            </form>
            {searchError && <p role="alert" className="text-red-400 text-sm">{searchError}</p>}

            {userDetails && (
              <div className="mt-4 p-4 bg-gray-900 rounded-lg border border-gray-700">
                <h3 className="font-bold mb-2">Bulunan Kayıtlar ({userDetails.history.length})</h3>
                <div className="max-h-60 overflow-y-auto space-y-2 pr-2">
                  {userDetails.history.map((h, i) => (
                    <div key={i} className={`p-2 text-sm rounded ${h.is_fraud ? 'bg-red-900/20 border border-red-800/50' : 'bg-gray-800'}`}>
                      <div className="flex justify-between">
                        <span className="font-bold">{h.amount} ₺</span>
                        <span className="text-gray-400">{h.location}</span>
                      </div>
                      {h.is_fraud && <p className="text-xs text-red-400 mt-1">{h.reasons}</p>}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>

      </div>
    </div>
  );
}
