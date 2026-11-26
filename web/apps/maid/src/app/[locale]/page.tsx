'use client';                                                        // LIFF sign-in runs in the browser
import { useEffect } from 'react';                                   // run once after the first render
import Opening from '@/components/Opening';                          // the storyboard player
import { api } from '@/lib/api';                                     // fetch + LINE ID token

export default function Home() {                                     // MINI App first page
  useEffect(() => {                                                  // sign in silently: creates the player on first open
    api('/api/v1/player').catch((e) => console.warn('sign-in failed', e));   // was /api/v1/me; not shown over the opening
  }, []);                                                            // only once
  return <Opening screen="scr01" file="s01_storyboard.json" />;      // opening screen 1 (序章)
}                                                                    // end of Home
