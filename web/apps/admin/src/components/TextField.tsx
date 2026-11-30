'use client';
// One 4-language text field of era.json ({en, ja, zh_tw, zh_cn, ...}): edits each language, saves on blur when changed.
import { useEffect, useState } from 'react';                         // local edit state

export type T4 = { en?: string | null; ja?: string | null; zh_tw?: string | null; zh_cn?: string | null; [k: string]: unknown };  // + extra keys (status)
const LANGS = ['zh_tw', 'zh_cn', 'ja', 'en'] as const;               // display order (the owner reads zh_tw first)

export default function TextField({ label, value, onSave, area }: {
  label: string; value: T4 | null | undefined; onSave: (v: T4) => void; area?: boolean }) {   // area = multi-line
  const [v, setV] = useState<T4>(value ?? {});                       // local copy being edited
  useEffect(() => setV(value ?? {}), [value]);                       // reload when the server copy changes
  const save = () => { if (JSON.stringify(v) !== JSON.stringify(value ?? {})) onSave(v); };   // only when changed; extra keys kept
  return (
    <div className="block">
      <div className="text-sm text-slate-600">{label}</div>          {/* field name */}
      {LANGS.map((l) => (
        <label key={l} className="mt-1 flex items-start gap-2">
          <span className="w-12 shrink-0 pt-1 font-mono text-xs text-slate-400">{l}</span>   {/* language code */}
          {area
            ? <textarea rows={3} value={(v[l] as string) ?? ''} onChange={(e) => setV({ ...v, [l]: e.target.value })}
                        onBlur={save} className="block w-full rounded border px-2 py-1" />      // long text
            : <input value={(v[l] as string) ?? ''} onChange={(e) => setV({ ...v, [l]: e.target.value })}
                     onBlur={save} className="block w-full rounded border px-2 py-1" />}        {/* short text */}
        </label>
      ))}
    </div>                                                           // saved when a field loses focus
  );
}
