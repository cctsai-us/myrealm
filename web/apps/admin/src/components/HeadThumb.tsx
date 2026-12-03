'use client';
// Owner 12-01: the admin lists show only small pictures; the file itself is downloaded only in the large view.
// GET /admin/assets/{id}/thumb (a few KB JPEG, cached by the browser): crop head = the top of the figure (found from
// its pixels on the server), center = the middle square (scenes), fit = the whole picture.
export default function HeadThumb({ id, crop = 'head', size = 112, onClick, title }: {
  id: string; crop?: 'head' | 'center' | 'fit'; size?: number; onClick?: (e: React.MouseEvent) => void; title?: string }) {
  return <img src={`/api/v1/admin/assets/${id}/thumb?size=${size * 2}&crop=${crop}`} alt="" title={title} onClick={onClick} loading="lazy"
              width={size} height={size} className="max-w-none shrink-0 cursor-zoom-in rounded border bg-white object-contain" style={{ width: size, height: size, minWidth: size }} />;   // never squeezed by a table column
}
