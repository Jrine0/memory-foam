import React, { useEffect, useState } from 'react';

interface Props { walletAddress: string }

const UserBalance: React.FC<Props> = ({ walletAddress }) => {
  const [versions, setVersions] = useState(0);
  const [latestHash, setLatestHash] = useState('');

  useEffect(() => {
    fetch(`http://localhost:8888/memory/${walletAddress}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (!d) return;
        setVersions(d.versions || 0);
        setLatestHash(d.latest?.payload_hash || '');
      });
  }, [walletAddress]);

  return <section className="bg-zinc-900/70 border border-green-700 rounded-2xl p-6"><h2 className="text-xl text-green-400 mb-4">Memory State</h2><p>Total versions: {versions}</p><p className="break-all text-xs text-zinc-300 mt-2">Latest payload hash: {latestHash || 'n/a'}</p></section>;
};

export default UserBalance;
