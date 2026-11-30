import { fileType, FILE_ICONS, FILE_ICON_PATH } from './fileMentionOptions';

export function FileTypeIcon({ name, mediaType = '', className = '' }: {
  name: string; mediaType?: string; className?: string;
}) {
  const icon = FILE_ICONS[fileType(name, mediaType)];
  return <svg aria-hidden="true" viewBox="0 0 20 23" width="18" height="20"
    className={`shrink-0 ${className}`} style={{ color: icon.color }}>
    <path d={FILE_ICON_PATH} fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />
    <text x="10" y="16" textAnchor="middle" fontSize="5.5" fill="currentColor" fontWeight="700">{icon.label}</text>
  </svg>;
}
