type PetraProvider = {
  connect: () => Promise<{ address: string }>;
};

type MartianProvider = {
  connect: () => Promise<{ address: string }>;
};

declare global {
  interface Window {
    aptos?: PetraProvider;
    martian?: MartianProvider;
  }
}

export function detectAptosWallets(): string[] {
  const wallets: string[] = [];

  if (window.aptos && typeof window.aptos.connect === 'function') {
    wallets.push('petra');
  }

  if (window.martian && typeof window.martian.connect === 'function') {
    wallets.push('martian');
  }

  return wallets;
}

export async function connectAptosWallet(walletName: 'petra' | 'martian'): Promise<string> {
  if (walletName === 'petra') {
    if (!window.aptos) {
      throw new Error('Petra wallet not found');
    }
    const account = await window.aptos.connect();
    return account.address;
  }

  if (!window.martian) {
    throw new Error('Martian wallet not found');
  }

  const account = await window.martian.connect();
  return account.address;
}
