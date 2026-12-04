// Money on the admin pages (owner 12-03): amounts are stored in minor units; setting shop_currencies gives the decimals.
export type Cur = { code: string; decimals: number };                // one shop_currencies entry

export function money(v: number, c: Cur | undefined): string {       // minor units -> "4.99" (USD) / "500" (TWD)
  const d = c?.decimals ?? 0;                                        // unknown currency: as stored
  return (v / 10 ** d).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
}
