// Sign-in on iOS / Android: LINE SDK (and Sign in with Apple) come later; until then no token.
export async function token(): Promise<string> {
  throw new Error('native sign-in not ready');
}
