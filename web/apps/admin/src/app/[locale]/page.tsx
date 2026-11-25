import { redirect } from 'next/navigation';

// The admin home is the asset review list.
export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  redirect(`/${locale}/assets`);
}
