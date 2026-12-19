import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { FileText } from 'lucide-react';
import { api } from '@/lib/api';
import { useI18n } from '@/i18n';
import { Skeleton } from '@/components/ui/Skeleton';
import { EmptyState } from '@/components/ui/EmptyState';

/**
 * The documents are markdown with a small, fixed vocabulary: headings, bold,
 * lists, tables, paragraphs. Rendering that here keeps a markdown dependency
 * out of the bundle and keeps the output predictable.
 */
function inline(text: string, key: number) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).filter(Boolean);
  return (
    <span key={key}>
      {parts.map((part, index) => {
        if (part.startsWith('**') && part.endsWith('**')) {
          return <strong key={index}>{part.slice(2, -2)}</strong>;
        }
        if (part.startsWith('`') && part.endsWith('`')) {
          return (
            <code key={index} className="rounded bg-surface-2 px-1 py-0.5 text-[0.9em]">
              {part.slice(1, -1)}
            </code>
          );
        }
        return <span key={index}>{part}</span>;
      })}
    </span>
  );
}

export function renderMarkdown(body: string) {
  const lines = body.replace(/\r\n/g, '\n').split('\n');
  const blocks: React.ReactNode[] = [];
  let list: string[] = [];
  let table: string[][] = [];
  let paragraph: string[] = [];

  const flushList = () => {
    if (list.length === 0) return;
    blocks.push(
      <ul key={`ul-${blocks.length}`} className="ms-5 list-disc space-y-1.5 text-sm leading-relaxed">
        {list.map((item, index) => (
          <li key={index}>{inline(item, index)}</li>
        ))}
      </ul>,
    );
    list = [];
  };

  const flushParagraph = () => {
    if (paragraph.length === 0) return;
    blocks.push(
      <p key={`p-${blocks.length}`} className="text-sm leading-relaxed">
        {inline(paragraph.join(' '), 0)}
      </p>,
    );
    paragraph = [];
  };

  const flushTable = () => {
    if (table.length === 0) return;
    const [head, ...rows] = table;
    blocks.push(
      <div key={`table-${blocks.length}`} className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr>
              {head.map((cell, index) => (
                <th key={index} className="border-b px-2 py-1.5 text-start font-semibold">
                  {inline(cell, index)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, rowIndex) => (
              <tr key={rowIndex}>
                {row.map((cell, cellIndex) => (
                  <td key={cellIndex} className="border-b px-2 py-1.5 align-top text-muted">
                    {inline(cell, cellIndex)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>,
    );
    table = [];
  };

  for (const raw of lines) {
    const line = raw.trimEnd();
    if (line.startsWith('|')) {
      const cells = line.split('|').slice(1, -1).map((cell) => cell.trim());
      if (cells.every((cell) => /^-{3,}$/.test(cell) || cell === '')) continue;
      table.push(cells);
      continue;
    }
    flushTable();
    if (line.startsWith('- ')) {
      flushParagraph();
      list.push(line.slice(2));
      continue;
    }
    if (list.length > 0 && line !== '') {
      // The markdown is hard-wrapped: a line that is not a new bullet continues
      // the one above it.
      list[list.length - 1] = `${list[list.length - 1]} ${line}`;
      continue;
    }
    flushList();
    if (line.startsWith('# ') || line.startsWith('## ')) {
      flushParagraph();
    }
    if (line.startsWith('# ')) {
      blocks.push(
        <h1 key={`h1-${blocks.length}`} className="text-2xl font-bold">
          {inline(line.slice(2), 0)}
        </h1>,
      );
    } else if (line.startsWith('## ')) {
      blocks.push(
        <h2 key={`h2-${blocks.length}`} className="mt-6 text-base font-semibold">
          {inline(line.slice(3), 0)}
        </h2>,
      );
    } else if (line === '') {
      flushParagraph();
    } else {
      // The markdown is hard-wrapped; consecutive lines are one paragraph.
      paragraph.push(line);
    }
  }
  flushList();
  flushTable();
  flushParagraph();
  return blocks;
}

export function LegalPage({ kind: declared }: { kind?: string } = {}) {
  const params = useParams();
  const kind = declared ?? params.kind ?? '';
  const { t, lang, setLang } = useI18n();
  const document = useQuery({
    queryKey: ['legal', kind, lang],
    queryFn: () => api.legal.read(kind, lang),
    retry: false,
  });
  const index = useQuery({ queryKey: ['legal-index', lang], queryFn: () => api.legal.index(lang) });

  if (document.isLoading) {
    return (
      <div className="mx-auto max-w-3xl space-y-3 px-4 py-10">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }
  if (!document.data) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-10">
        <EmptyState icon={<FileText className="h-6 w-6" />} title={t('legal.notFound')} />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-10">
      <div className="mb-6 flex items-center justify-between gap-3">
        <Link to="/" className="inline-flex items-center gap-2 text-sm font-semibold">
          <span className="grid h-8 w-8 place-items-center rounded-lg bg-[image:var(--gradient)] text-sm font-bold text-white">B</span>
          {t('common.appName')}
        </Link>
        <div className="flex items-center gap-3">
          <button
            type="button"
            className="text-xs text-muted hover:text-[color:var(--text)]"
            onClick={() => setLang(lang === 'ar' ? 'en' : 'ar')}
          >
            {lang === 'ar' ? 'English' : 'العربية'}
          </button>
          <Link to="/home" className="text-xs text-muted hover:text-[color:var(--text)]">
            {t('legal.backToApp')}
          </Link>
        </div>
      </div>
      <nav className="mb-6 flex flex-wrap gap-2 text-xs">
        {index.data?.map((item) => (
          <Link
            key={item.kind}
            to={`/${item.kind}`}
            className={
              item.kind === kind
                ? 'rounded-full bg-[color:var(--primary)] px-3 py-1 font-semibold text-white'
                : 'rounded-full border px-3 py-1 text-muted hover:text-[color:var(--text)]'
            }
          >
            {item.title}
          </Link>
        ))}
      </nav>
      <article className="card space-y-3 p-6">
        <p className="text-[11px] uppercase tracking-wide text-muted">
          {t('legal.version', { version: document.data.version })}
        </p>
        {renderMarkdown(document.data.body)}
      </article>
    </div>
  );
}
