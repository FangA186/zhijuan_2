import { useEffect, useRef, useState } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { preparationState } from './preparationState';

/** Only a confirmed result advances the UI; a successful HTTP receipt is not completion. */
export function usePreparationAdvance(snapshot: WorkbenchSnapshot, selected: number, next: () => void) {
  const [accepted, setAccepted] = useState(0);
  const advance = useRef(next);
  advance.current = next;
  const key = 'workbench-preparation-await:' + snapshot.session_id;
  const status = preparationState(snapshot);
  const onSubmitted = () => {
    sessionStorage.setItem(key, 'pending');
    setAccepted(value => value + 1);
  };
  useEffect(() => {
    if (status.preparing && status.pending) sessionStorage.setItem(key, snapshot.task!.id);
    if (status.unsuccessful) { sessionStorage.removeItem(key); return; }
    if (status.ready && sessionStorage.getItem(key)) {
      sessionStorage.removeItem(key);
      if (selected === 0) advance.current();
    }
  }, [key, accepted, selected, snapshot.version, snapshot.task?.id, snapshot.task?.status,
    status.ready, status.pending, status.preparing, status.unsuccessful]);
  return onSubmitted;
}
