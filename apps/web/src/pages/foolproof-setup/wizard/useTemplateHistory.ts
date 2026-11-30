import { useCallback, useReducer } from 'react';
import type { TemplateDocument } from '../../../types/templateDocument';

type State = { document: TemplateDocument | null; past: TemplateDocument[]; future: TemplateDocument[] };
type Action = { type: 'change' | 'replace'; document: TemplateDocument } | { type: 'undo' | 'redo' };
function reducer(state: State, action: Action): State {
  if (action.type === 'replace') return { document: action.document, past: [], future: [] };
  if (action.type === 'change') return !state.document || JSON.stringify(state.document) === JSON.stringify(action.document)
    ? state : { document: action.document, past: [...state.past.slice(-99), state.document], future: [] };
  if (action.type === 'undo') return state.past.length ? { document: state.past.at(-1)!, past: state.past.slice(0, -1), future: state.document ? [state.document, ...state.future] : state.future } : state;
  return state.future.length ? { document: state.future[0], past: state.document ? [...state.past, state.document] : state.past, future: state.future.slice(1) } : state;
}

export function useTemplateHistory() {
  const [state, dispatch] = useReducer(reducer, { document: null, past: [], future: [] });
  return {
    document: state.document,
    change: useCallback((document: TemplateDocument) => dispatch({ type: 'change', document }), []),
    replace: useCallback((document: TemplateDocument) => dispatch({ type: 'replace', document }), []),
    undo: useCallback(() => dispatch({ type: 'undo' }), []), redo: useCallback(() => dispatch({ type: 'redo' }), []),
    canUndo: state.past.length > 0, canRedo: state.future.length > 0,
  };
}
