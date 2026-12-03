// Old address (owner 12-01: the page moved under 系統); bookmarks still work.
import { redirect } from 'next/navigation';

export default async function Old({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  redirect(`/${locale}/system/settings`);                                   // 系統 › 遊戲設定
}
