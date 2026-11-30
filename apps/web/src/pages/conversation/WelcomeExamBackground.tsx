import {
  ChineseEssaySheet,
  EnglishPaperSheet,
  MathGeometrySheet,
  MathTextSheet,
  PhysicsPaperSheet,
} from './WelcomeExamSheets';
import './welcomeExamBackground.css';

export function WelcomeExamBackground() {
  return (
    <div className="wb-exam-bg" aria-hidden="true">
      <div className="wb-exam-sheet wb-sheet-tl">
        <MathTextSheet />
      </div>
      <div className="wb-exam-sheet wb-sheet-ml">
        <MathGeometrySheet />
      </div>
      <div className="wb-exam-sheet wb-sheet-fl">
        <ChineseEssaySheet withHeader={false} />
      </div>
      <div className="wb-exam-sheet wb-sheet-bl">
        <ChineseEssaySheet />
      </div>
      <div className="wb-exam-sheet wb-sheet-tr">
        <ChineseEssaySheet withHeader={false} />
      </div>
      <div className="wb-exam-sheet wb-sheet-er">
        <EnglishPaperSheet />
      </div>
      <div className="wb-exam-sheet wb-sheet-mr">
        <ChineseEssaySheet />
      </div>
      <div className="wb-exam-sheet wb-sheet-br">
        <PhysicsPaperSheet />
      </div>
      <div className="wb-exam-sheet wb-sheet-fr">
        <PhysicsPaperSheet withDiagram />
      </div>
      <div className="wb-exam-bg-veil" />
    </div>
  );
}
