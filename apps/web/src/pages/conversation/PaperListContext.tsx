import { createContext, useContext } from 'react';
import type { PaperListController } from './usePaperList';

export const PaperListContext = createContext<PaperListController | null>(null);

export function usePaperListContext(): PaperListController | null {
  return useContext(PaperListContext);
}
