export interface DurationSources {
  hash: string;
  conflict: boolean;
  candidates: {
    minutes: number;
    sources: {label: string; source_id: string; quote: string}[];
  }[];
}

export interface DurationGuidance {
  duration_sources?: DurationSources;
}
