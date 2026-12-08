import { Fragment } from 'react';

/** Tiny, safe markdown: paragraphs and **bold** only (no HTML injection). */
export function Md({ text }: { text: string }) {
  return (
    <>
      {text.split(/\n{2,}/).map((para, i) => (
        <p key={i} className="mb-2 last:mb-0">
          {para.split(/(\*\*[^*]+\*\*)/g).map((part, j) =>
            part.startsWith('**') && part.endsWith('**') ? <b key={j} className="font-semibold">{part.slice(2, -2)}</b> : <Fragment key={j}>{part}</Fragment>,
          )}
        </p>
      ))}
    </>
  );
}
