import { RotateCcw, RotateCw, ZoomIn, ZoomOut } from 'lucide-react';

interface Props {
  zoom: number;
  setZoom: React.Dispatch<React.SetStateAction<number>>;
  setRotation: React.Dispatch<React.SetStateAction<number>>;
}

export function FilePreviewImageToolbar({ zoom, setZoom, setRotation }: Props) {
  return (
    <div className="flex items-center gap-1 border-r border-zinc-800 pr-2 text-zinc-300">
      <button
        type="button"
        title="逆时针旋转90°"
        onClick={() => setRotation(r => (r - 90 + 360) % 360)}
        className="flex items-center gap-1 rounded-lg p-1.5 hover:bg-zinc-800 hover:text-white"
      >
        <RotateCcw size={15} />
      </button>
      <button
        type="button"
        title="顺时针旋转90°"
        onClick={() => setRotation(r => (r + 90) % 360)}
        className="flex items-center gap-1 rounded-lg p-1.5 hover:bg-zinc-800 hover:text-white"
      >
        <RotateCw size={15} />
      </button>
      <button
        type="button"
        title="缩小"
        onClick={() => setZoom(z => Math.max(0.4, Number((z - 0.2).toFixed(1))))}
        className="rounded-lg p-1.5 hover:bg-zinc-800 hover:text-white"
      >
        <ZoomOut size={15} />
      </button>
      <span className="text-[11px] min-w-[38px] text-center font-mono text-zinc-400">
        {Math.round(zoom * 100)}%
      </span>
      <button
        type="button"
        title="放大"
        onClick={() => setZoom(z => Math.min(3, Number((z + 0.2).toFixed(1))))}
        className="rounded-lg p-1.5 hover:bg-zinc-800 hover:text-white"
      >
        <ZoomIn size={15} />
      </button>
      <button
        type="button"
        title="重置"
        onClick={() => { setZoom(1); setRotation(0); }}
        className="rounded-lg px-2 py-1 text-[11px] font-medium text-zinc-400 hover:bg-zinc-800 hover:text-white"
      >
        重置
      </button>
    </div>
  );
}
