import test from 'node:test';
import assert from 'node:assert/strict';
import {loadMentionModule} from './frontend_file_mentions_harness.mjs';
const {detachLinkedPreviewStyles,applyExplicitCharacterColors}=loadMentionModule('docxPreviewStyles');

test('linked counterpart cannot override paragraph color, while style definitions remain intact',()=>{
 const black={color:'#000000'},blue={color:'#17365D'};
 const styles=[{target:'p',linked:'TitleChar',styles:[{target:'span',values:black}]},
  {target:'span',linked:'Title',styles:[{target:'span',values:blue}]}];
 detachLinkedPreviewStyles(styles);
 assert.deepEqual(styles.map(s=>s.linked),[null,null]);
 assert.equal(styles[0].styles[0].values,black);assert.equal(styles[1].styles[0].values,blue);
});
test('explicit character colors override paragraph styles but not direct run colors',()=>{
 const previous=globalThis.CSS;globalThis.CSS={escape:s=>s};
 try {
  const inherited={style:{color:''}},direct={style:{color:'rgb(255, 0, 0)'}};
  const selectors=[];
  applyExplicitCharacterColors({querySelectorAll:s=>{selectors.push(s);return[inherited,direct];}},[
   {target:'span',cssName:'final-doc_titlechar',styles:[{target:'span',values:{color:'#17365D'}}]},
   {target:'p',cssName:'final-doc_title',styles:[{target:'span',values:{color:'#000000'}}]},
  ]);
  assert.deepEqual(selectors,['span.final-doc_titlechar']);
  assert.equal(inherited.style.color,'#17365D');assert.equal(direct.style.color,'rgb(255, 0, 0)');
 } finally {globalThis.CSS=previous;}
});
