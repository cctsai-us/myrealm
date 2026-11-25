'use client';                                                        // LIFF sign-in runs in the browser
import { useEffect } from 'react';
import Opening from '@/components/Opening';                          // the storyboard player
import { api } from '@/lib/api';                                     // fetch + LINE ID token

export default function Home() {
  useEffect(() => {                                                  // sign in silently: creates the player on first open
    api('/api/v1/me').catch((e) => console.warn('sign-in failed', e));   // not shown over the opening
  }, []);
  return <Opening screen="scr01" file="s01_storyboard.json" />;      // opening screen 1 (序章)
}
