export function paperTextBlocks(text: string): ({kind:'text';text:string}|{kind:'table';rows:string[][]})[] {
  const lines=text.split('\n'), blocks: ReturnType<typeof paperTextBlocks>=[];
  let plain:string[]=[], i=0;
  while(i<lines.length){
    if(!lines[i].trim().startsWith('|') || !lines[i].trim().endsWith('|')){plain.push(lines[i++]);continue;}
    let end=i;while(end<lines.length && lines[end].trim().startsWith('|') && lines[end].trim().endsWith('|'))end++;
    const raw=lines.slice(i,end), rows=raw.map(line=>line.trim().slice(1,-1).split(/(?<!\\)\|/).map(c=>c.trim().replace(/\\\|/g,'|')));
    if(rows.length>=2 && rows[0].length>=2 && rows.every(row=>row.length===rows[0].length)){
      if(plain.length)blocks.push({kind:'text',text:plain.join('\n')});plain=[];
      if(rows[1].every(c=>/^:?-{3,}:?$/.test(c)))rows.splice(1,1);
      blocks.push({kind:'table',rows});
    }else plain.push(...raw);
    i=end;
  }
  if(plain.length)blocks.push({kind:'text',text:plain.join('\n')});
  return blocks;
}

export function PaperText({text}:{text:string}) {
  return <>{paperTextBlocks(text).map((block,index)=>block.kind==='text'
    ? <span key={index} className="whitespace-pre-wrap">{block.text}</span>
    : <span key={index} role="table" className="my-2 block overflow-x-auto border border-zinc-300">
      {block.rows.map((row,r)=><span key={r} role="row" className="grid" style={{gridTemplateColumns:`repeat(${row.length}, minmax(6rem, 1fr))`}}>
        {row.map((cell,c)=><span key={c} role={r===0?'columnheader':'cell'} className={`border border-zinc-200 p-2 ${r===0?'bg-zinc-50 font-medium':''}`}>{cell}</span>)}
      </span>)}
    </span>)}</>;
}
