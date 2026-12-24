import React, { useMemo, useState } from 'react';
import {
  Check,
  ChevronDown,
  ChevronRight,
  Columns2,
  Copy,
  Download,
  Search,
  ShieldAlert,
} from 'lucide-react';
import type { ArtifactTabPayload } from './developerTypes';

interface JsonInspectorPanelProps {
  artifacts: ArtifactTabPayload[];
  isRestrictedDomain: boolean;
}

function JsonTreeNode({
  name,
  value,
  depth = 0,
  searchTerm,
}: {
  name?: string;
  value: unknown;
  depth?: number;
  searchTerm: string;
}) {
  const isObject = value !== null && typeof value === 'object';
  const isArray = Array.isArray(value);
  const [expanded, setExpanded] = useState(depth < 2);

  const lowerSearch = searchTerm.trim().toLowerCase();
  const keyMatches =
    lowerSearch && name ? name.toLowerCase().includes(lowerSearch) : false;

  if (!isObject) {
    let valClass = 'text-[#287B69]';
    let display = JSON.stringify(value);
    if (typeof value === 'string') {
      if (value.includes('[REDACTED')) {
        valClass = 'text-[#B94B47] font-semibold';
      } else {
        valClass = 'text-[#287B69]';
      }
      display = `"${value}"`;
    } else if (typeof value === 'number') {
      valClass = 'text-[#1F4B7A]';
    } else if (typeof value === 'boolean') {
      valClass = 'text-[#8A6836] font-semibold';
    } else if (value === null) {
      valClass = 'text-[#697586] italic';
      display = 'null';
    }

    const valMatches =
      lowerSearch && display.toLowerCase().includes(lowerSearch);
    const highlight = keyMatches || valMatches;

    return (
      <div
        className={`pl-4 py-0.5 font-mono text-[12px] leading-relaxed rounded ${
          highlight ? 'bg-[#FDF4DE]' : ''
        }`}
      >
        {name !== undefined && (
          <span className="text-[#17283E] font-medium">&quot;{name}&quot;: </span>
        )}
        <span className={`${valClass} break-all`}>{display}</span>
      </div>
    );
  }

  const entries = isArray
    ? value.map((item, idx) => [String(idx), item] as const)
    : Object.entries(value as Record<string, unknown>);
  const preview = isArray ? `Array(${entries.length})` : `{${entries.length} keys}`;

  return (
    <div className={depth > 0 ? 'pl-4 border-l border-[#EAE6DE] ml-1.5' : ''}>
      <button
        type="button"
        onClick={() => setExpanded((e) => !e)}
        className={`w-full text-left flex items-center gap-1 py-0.5 px-1 rounded hover:bg-[#F5F2EB] font-mono text-[12px] ${
          keyMatches ? 'bg-[#FDF4DE]' : ''
        }`}
      >
        {expanded ? (
          <ChevronDown className="w-3.5 h-3.5 text-[#8A6836] shrink-0" />
        ) : (
          <ChevronRight className="w-3.5 h-3.5 text-[#8A6836] shrink-0" />
        )}
        {name !== undefined && (
          <span className="text-[#17283E] font-medium">&quot;{name}&quot;: </span>
        )}
        <span className="text-[#697586] text-[11px]">{preview}</span>
      </button>
      {expanded && (
        <div className="mt-0.5">
          {entries.map(([k, v]) => (
            <JsonTreeNode
              key={k}
              name={isArray ? undefined : k}
              value={v}
              depth={depth + 1}
              searchTerm={searchTerm}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export const JsonInspectorPanel: React.FC<JsonInspectorPanelProps> = ({
  artifacts,
  isRestrictedDomain,
}) => {
  const [activeKey, setActiveKey] = useState<string>(artifacts[0]?.key || '');
  const [viewMode, setViewMode] = useState<'tree' | 'raw'>('tree');
  const [compareMode, setCompareMode] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [copied, setCopied] = useState(false);

  const selected = useMemo(
    () => artifacts.find((a) => a.key === activeKey) ?? artifacts[0] ?? null,
    [artifacts, activeKey],
  );

  const rawArtifact = artifacts.find(
    (a) => a.key === 'PARSED_JSON' || a.key === 'RAW_MODEL_RESPONSE_REDACTED',
  );
  const validatedArtifact = artifacts.find((a) => a.key === 'VALIDATED_GRIEVANCE');
  const canCompare = Boolean(rawArtifact && validatedArtifact);

  if (artifacts.length === 0) {
    return (
      <div className="rounded-2xl border border-[#E8E4DC] bg-white p-6 text-center text-[13px] text-[#697586]">
        No structured JSON artifacts have been recorded for this execution yet.
      </div>
    );
  }

  const formattedJson = selected ? JSON.stringify(selected.data, null, 2) : '';

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(formattedJson);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard unavailable
    }
  };

  const handleDownload = () => {
    if (!selected) return;
    const blob = new Blob([formattedJson], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `cipher-${selected.key.toLowerCase()}-seq${selected.sequence_no}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="rounded-2xl border border-[#E8E4DC] bg-white overflow-hidden">
      <div className="border-b border-[#E8E4DC] bg-[#FBF9F4] px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-mono text-[10.5px] uppercase tracking-[0.16em] text-[#8A6836]">
            Structured Artifact Inspector
          </p>
          <p className="text-[13.5px] font-semibold text-[#17283E]">
            Sanitized JSON Payloads
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {canCompare && (
            <button
              type="button"
              onClick={() => setCompareMode((c) => !c)}
              className={`inline-flex items-center gap-1.5 px-3 h-8 rounded-lg text-[12px] font-medium border transition-colors ${
                compareMode
                  ? 'bg-[#17283E] text-white border-[#17283E]'
                  : 'bg-white text-[#17283E] border-[#DCD6C9] hover:bg-[#F6F1E7]'
              }`}
            >
              <Columns2 className="w-3.5 h-3.5" />
              Compare Raw vs Validated
            </button>
          )}
          <div className="inline-flex rounded-lg border border-[#DCD6C9] bg-white p-0.5">
            <button
              type="button"
              onClick={() => setViewMode('tree')}
              className={`px-2.5 h-7 rounded-md text-[11.5px] font-medium ${
                viewMode === 'tree' ? 'bg-[#17283E] text-white' : 'text-[#4F5D71]'
              }`}
            >
              Tree
            </button>
            <button
              type="button"
              onClick={() => setViewMode('raw')}
              className={`px-2.5 h-7 rounded-md text-[11.5px] font-medium ${
                viewMode === 'raw' ? 'bg-[#17283E] text-white' : 'text-[#4F5D71]'
              }`}
            >
              Raw
            </button>
          </div>
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1.5 px-2.5 h-8 rounded-lg border border-[#DCD6C9] bg-white hover:bg-[#F6F1E7] text-[12px] font-medium text-[#17283E]"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-[#287B69]" /> : <Copy className="w-3.5 h-3.5" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
          <button
            type="button"
            onClick={handleDownload}
            className="inline-flex items-center gap-1.5 px-2.5 h-8 rounded-lg border border-[#DCD6C9] bg-white hover:bg-[#F6F1E7] text-[12px] font-medium text-[#17283E]"
          >
            <Download className="w-3.5 h-3.5" />
            Export
          </button>
        </div>
      </div>

      {!compareMode && (
        <div className="border-b border-[#E8E4DC] px-4 py-2 flex flex-wrap gap-1.5 bg-[#F8F7F3]/70">
          {artifacts.map((art) => (
            <button
              key={art.key}
              type="button"
              onClick={() => setActiveKey(art.key)}
              className={`px-3 py-1.5 rounded-lg text-[12px] font-medium whitespace-nowrap transition-colors ${
                selected?.key === art.key
                  ? 'bg-[#17283E] text-white'
                  : 'bg-white text-[#4F5D71] border border-[#E8E4DC] hover:text-[#17283E]'
              }`}
            >
              {art.label}
            </button>
          ))}
        </div>
      )}

      {(isRestrictedDomain || selected?.redaction_applied) && (
        <div className="px-4 py-2 border-b border-[#E7C6C4]/60 bg-[#FCF3F2] flex items-center gap-2 text-[12px] text-[#8B2F2B]">
          <ShieldAlert className="w-4 h-4 shrink-0" />
          <span>
            {isRestrictedDomain
              ? 'Restricted domain protection active (WOMEN_SAFETY / CHILD_SAFETY): sensitive narratives and excerpts are redacted server-side.'
              : `Server-side redaction applied (${selected?.redacted_fields.length || 0} field(s) masked).`}
          </span>
        </div>
      )}

      <div className="px-4 py-2.5 border-b border-[#EAE6DE] flex items-center gap-2">
        <Search className="w-4 h-4 text-[#8E98A6]" />
        <input
          type="text"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          placeholder="Search keys or values..."
          className="flex-1 text-[12.5px] bg-transparent outline-none text-[#17283E] placeholder:text-[#8E98A6]"
        />
        {selected && !compareMode && (
          <span className="font-mono text-[10.5px] text-[#697586]">
            seq #{selected.sequence_no} · {selected.provider_name || selected.stage}
          </span>
        )}
      </div>

      {compareMode && rawArtifact && validatedArtifact ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-[#E8E4DC]">
          <div className="p-4 max-h-[460px] overflow-auto">
            <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-[#8A6836] mb-2">
              {rawArtifact.label}
            </p>
            <JsonTreeNode value={rawArtifact.data} depth={0} searchTerm={searchTerm} />
          </div>
          <div className="p-4 max-h-[460px] overflow-auto">
            <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-[#287B69] mb-2">
              {validatedArtifact.label}
            </p>
            <JsonTreeNode value={validatedArtifact.data} depth={0} searchTerm={searchTerm} />
          </div>
        </div>
      ) : selected ? (
        <div className="p-4 max-h-[460px] overflow-auto bg-[#FBFBF9]">
          {viewMode === 'tree' ? (
            <JsonTreeNode value={selected.data} depth={0} searchTerm={searchTerm} />
          ) : (
            <pre className="font-mono text-[12px] leading-relaxed text-[#17283E] whitespace-pre-wrap break-words">
              {formattedJson}
            </pre>
          )}
        </div>
      ) : null}
    </div>
  );
};
