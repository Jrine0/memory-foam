import React, { useState } from 'react';
import PopUp from './PopUp';
import UserBalance from './UserBalance';

interface DashboardProps {
  wallet: string;
  onDisconnect: () => void;
}

const Dashboard: React.FC<DashboardProps> = ({ wallet, onDisconnect }) => {
  const [payloadRef, setPayloadRef] = useState('');
  const [isPublic, setIsPublic] = useState(false);
  const [version, setVersion] = useState<number | null>(null);
  const [isModalVisible, setModalVisible] = useState(false);
  const [balanceRefreshKey, setBalanceRefreshKey] = useState(0);

  const updateMemory = async () => {
    const res = await fetch('http://localhost:8888/memory/update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ owner: wallet, actor: wallet, payload_ref: payloadRef, is_public: isPublic }),
    });
    const data = await res.json();
    if (res.ok) {
      setVersion(data.memory.version);
      setModalVisible(true);
      setBalanceRefreshKey((x) => x + 1);
      setPayloadRef('');
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-green-900 via-green-1000 to-gray-900 text-white font-sans">
      <nav className="bg-black/30 backdrop-blur-md shadow-md sticky top-0 z-10 border-b border-green-900">
        <div className="max-w-7xl mx-auto px-4 py-4 flex justify-between items-center">
          <h1 className="text-3xl font-extrabold text-green-400 tracking-wider">memory foam</h1>
          <button className="bg-red-600 hover:bg-red-700 text-white px-4 py-2 rounded-md" onClick={onDisconnect}>Disconnect</button>
        </div>
      </nav>
      <main className="max-w-5xl mx-auto px-6 py-10 grid md:grid-cols-2 gap-8">
        <section className="bg-zinc-900/70 border border-green-700 rounded-2xl p-6">
          <h2 className="text-xl text-green-400 mb-4">Update Adaptive Memory</h2>
          <textarea value={payloadRef} onChange={(e) => setPayloadRef(e.target.value)} placeholder="IPFS CID / DB key / encrypted blob reference" className="w-full h-32 p-3 rounded bg-zinc-800" />
          <label className="flex items-center gap-2 my-3"><input type="checkbox" checked={isPublic} onChange={(e) => setIsPublic(e.target.checked)} /> Public readable</label>
          <button onClick={updateMemory} className="bg-green-600 px-4 py-2 rounded">Write Memory Version</button>
        </section>
        <UserBalance key={balanceRefreshKey} walletAddress={wallet} />
      </main>
      <PopUp isVisible={isModalVisible} onClose={() => setModalVisible(false)} points={version} tokens={null} />
    </div>
  );
};

export default Dashboard;
