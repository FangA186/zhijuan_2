import { BookOpen, ChevronRight } from 'lucide-react';
import type { RefObject } from 'react';
import type { SelectedTextbook } from '../../types/curriculumSelection';
import { TextbookStack } from './TextbookStack';

export function SelectedTextbookCard({ books, bookButton, onChoose, unitHint }: {
  books: SelectedTextbook[]; bookButton: RefObject<HTMLButtonElement | null>; onChoose: () => void;
  unitHint?: string;
}) {
  return <section className="wb-material-card wb-selected-textbooks" aria-label="已选教材">
    <div className="wb-material-card-heading"><BookOpen size={21} strokeWidth={1.5} aria-hidden="true" />
      <span>教材</span>
      <small className={`wb-book-count${books.length > 1 ? ' is-combined' : ''}`}>
        {books.length > 1 ? `合考 ${books.length} 本` : `${books.length} 本`}
      </small>
      <button ref={bookButton} type="button" className="wb-icon-button" style={{ marginLeft: 'auto' }} aria-label="选择教材" title="更换教材与范围" onClick={onChoose}><ChevronRight size={18}/></button>
    </div>
    <TextbookStack key={books.map(book => book.material_id).join('|')} books={books} onChoose={onChoose}/>
    {unitHint && <small style={{ marginTop: 4 }}>{unitHint}</small>}
  </section>;
}
