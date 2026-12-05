import React from 'react'

function renderInline(text, keyPrefix = 'in') {
  if (!text) return null
  const tokens = []
  // Match inline code `...`, bold **...**, italic *...*, markdown link [label](url), or safe <br> breaks
  const regex = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\)|<br\s*\/?>)/gi
  let lastIndex = 0
  let match
  let idx = 0

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      tokens.push(text.slice(lastIndex, match.index))
    }
    const token = match[0]
    const k = `${keyPrefix}-${idx++}`
    if (/^<br\s*\/?>$/i.test(token)) {
      tokens.push(<br key={k} />)
    } else if (token.startsWith('`') && token.endsWith('`')) {
      tokens.push(
        <code
          key={k}
          className="rounded bg-slate-200/70 px-1 py-0.5 font-mono text-[0.85em] text-slate-900"
        >
          {token.slice(1, -1)}
        </code>,
      )
    } else if (token.startsWith('**') && token.endsWith('**')) {
      tokens.push(
        <strong key={k} className="font-semibold">
          {token.slice(2, -2)}
        </strong>,
      )
    } else if (token.startsWith('*') && token.endsWith('*')) {
      tokens.push(
        <em key={k} className="italic">
          {token.slice(1, -1)}
        </em>,
      )
    } else if (token.startsWith('[')) {
      const m = token.match(/^\[([^\]]+)\]\(([^)]+)\)$/)
      if (m) {
        const [, label, href] = m
        const safeHref = /^https?:\/\/|^\/(?!\/)/i.test(href) ? href : null
        if (safeHref) {
          tokens.push(
            <a
              key={k}
              href={safeHref}
              target={safeHref.startsWith('http') ? '_blank' : undefined}
              rel={safeHref.startsWith('http') ? 'noreferrer' : undefined}
              className="font-medium text-[#087A5B] underline hover:text-[#064B3C]"
            >
              {label}
            </a>,
          )
        } else {
          tokens.push(label)
        }
      } else {
        tokens.push(token)
      }
    }
    lastIndex = regex.lastIndex
  }

  if (lastIndex < text.length) {
    tokens.push(text.slice(lastIndex))
  }
  return tokens
}

function parseTableRows(blockLines) {
  if (blockLines.length < 2) return null
  const splitRow = (line) =>
    line
      .trim()
      .replace(/^\|/, '')
      .replace(/\|$/, '')
      .split('|')
      .map((cell) => cell.trim())

  const headerCells = splitRow(blockLines[0])
  const sepLine = blockLines[1].trim()
  if (!/^\|?[\s:-]+\|[\s|:-]*$/.test(sepLine)) {
    return null
  }
  const bodyRows = blockLines.slice(2).map(splitRow)
  return { headerCells, bodyRows }
}

/**
 * Lightweight pure-React Markdown renderer (no dangerouslySetInnerHTML).
 * Supports headings, paragraphs, bold/italic, inline code, fenced code blocks,
 * bullet & numbered lists, blockquotes, and tables.
 */
export function MarkdownMessage({ content, isUser = false }) {
  if (!content) return null
  if (isUser) {
    return <p className="whitespace-pre-wrap leading-relaxed">{content}</p>
  }

  const normalized = String(content).replace(/\r\n/g, '\n')
  const segments = []
  const fenceRegex = /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g
  let lastIdx = 0
  let match

  while ((match = fenceRegex.exec(normalized)) !== null) {
    if (match.index > lastIdx) {
      segments.push({ type: 'markdown', text: normalized.slice(lastIdx, match.index) })
    }
    segments.push({ type: 'code', lang: match[1] || '', code: match[2] })
    lastIdx = fenceRegex.lastIndex
  }
  if (lastIdx < normalized.length) {
    segments.push({ type: 'markdown', text: normalized.slice(lastIdx) })
  }

  const elements = []

  segments.forEach((seg, segIdx) => {
    if (seg.type === 'code') {
      elements.push(
        <pre
          key={`code-${segIdx}`}
          className="my-2 overflow-x-auto rounded-lg bg-[#07372F] p-3 font-mono text-xs text-emerald-50"
        >
          <code>{seg.code.replace(/\n$/, '')}</code>
        </pre>,
      )
      return
    }

    const lines = seg.text.split('\n')
    let i = 0
    while (i < lines.length) {
      const line = lines[i]
      if (!line.trim()) {
        i++
        continue
      }

      // Headings
      const headingMatch = line.match(/^(#{1,4})\s+(.+)$/)
      if (headingMatch) {
        const level = headingMatch[1].length
        const cls =
          level === 1
            ? 'mt-3 mb-1.5 text-base font-bold text-slate-900'
            : level === 2
              ? 'mt-2.5 mb-1 text-sm font-bold text-slate-900'
              : 'mt-2 mb-1 text-sm font-semibold text-slate-900'
        elements.push(
          <div key={`h-${segIdx}-${i}`} className={cls}>
            {renderInline(headingMatch[2], `hi-${segIdx}-${i}`)}
          </div>,
        )
        i++
        continue
      }

      // Tables
      if (line.trim().startsWith('|') && i + 1 < lines.length && lines[i + 1].includes('|')) {
        const tblLines = []
        while (i < lines.length && lines[i].trim().startsWith('|')) {
          tblLines.push(lines[i])
          i++
        }
        const parsed = parseTableRows(tblLines)
        if (parsed) {
          elements.push(
            <div key={`tbl-${segIdx}-${i}`} className="my-2 overflow-x-auto rounded-lg border border-slate-200 bg-white">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50">
                  <tr>
                    {parsed.headerCells.map((h, hi) => (
                      <th key={hi} className="px-3 py-2 text-left font-semibold text-slate-700">
                        {renderInline(h, `th-${segIdx}-${i}-${hi}`)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {parsed.bodyRows.map((row, ri) => (
                    <tr key={ri}>
                      {row.map((cell, ci) => (
                        <td key={ci} className="px-3 py-1.5 text-slate-700">
                          {renderInline(cell, `td-${segIdx}-${i}-${ri}-${ci}`)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>,
          )
          continue
        }
      }

      // Unordered list
      if (/^\s*[-*•]\s+/.test(line)) {
        const items = []
        while (i < lines.length && /^\s*[-*•]\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*[-*•]\s+/, ''))
          i++
        }
        elements.push(
          <ul key={`ul-${segIdx}-${i}`} className="my-1.5 list-disc space-y-1 pl-5 leading-relaxed">
            {items.map((item, idx) => (
              <li key={idx}>{renderInline(item, `uli-${segIdx}-${i}-${idx}`)}</li>
            ))}
          </ul>,
        )
        continue
      }

      // Ordered list
      if (/^\s*\d+\.\s+/.test(line)) {
        const items = []
        while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*\d+\.\s+/, ''))
          i++
        }
        elements.push(
          <ol key={`ol-${segIdx}-${i}`} className="my-1.5 list-decimal space-y-1 pl-5 leading-relaxed">
            {items.map((item, idx) => (
              <li key={idx}>{renderInline(item, `oli-${segIdx}-${i}-${idx}`)}</li>
            ))}
          </ol>,
        )
        continue
      }

      // Blockquote
      if (line.trim().startsWith('> ')) {
        const quoteLines = []
        while (i < lines.length && lines[i].trim().startsWith('> ')) {
          quoteLines.push(lines[i].replace(/^\s*>\s?/, ''))
          i++
        }
        elements.push(
          <blockquote
            key={`bq-${segIdx}-${i}`}
            className="my-2 border-l-2 border-[#087A5B]/50 pl-3 text-[#64756D] italic"
          >
            {renderInline(quoteLines.join(' '), `bqi-${segIdx}-${i}`)}
          </blockquote>,
        )
        continue
      }

      // Paragraph block
      const paraLines = []
      while (
        i < lines.length &&
        lines[i].trim() &&
        !/^(#{1,4})\s+/.test(lines[i]) &&
        !/^\s*[-*•]\s+/.test(lines[i]) &&
        !/^\s*\d+\.\s+/.test(lines[i]) &&
        !lines[i].trim().startsWith('> ') &&
        !lines[i].trim().startsWith('|')
      ) {
        paraLines.push(lines[i])
        i++
      }
      elements.push(
        <p key={`p-${segIdx}-${i}`} className="my-1.5 whitespace-pre-wrap leading-relaxed first:mt-0 last:mb-0">
          {renderInline(paraLines.join('\n'), `pi-${segIdx}-${i}`)}
        </p>,
      )
    }
  })

  return <div className="text-sm text-slate-800">{elements}</div>
}
