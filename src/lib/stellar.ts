type FreighterApi = {
  requestAccess: () => Promise<string[]>;
  getAddress: () => Promise<{ address: string }>;
};

declare global {
  interface Window {
    freighterApi?: FreighterApi;
  }
}

export function detectStellarWallets(): string[] {
  if (window.freighterApi) return ['freighter'];
  return [];
}

export async function connectStellarWallet(): Promise<string> {
  if (!window.freighterApi) throw new Error('Freighter wallet not found');
  await window.freighterApi.requestAccess();
  const { address } = await window.freighterApi.getAddress();
  return address;
}
