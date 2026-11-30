"""Compare actual source and student image occurrences in their physical page flows."""
def image_flow_failures(source_pdf,actual_pdf,columns,frame_binding=None):
    import pypdfium2 as pdfium
    failures=[]
    with pdfium.PdfDocument(source_pdf) as source, pdfium.PdfDocument(actual_pdf) as actual:
        if len(source)!=len(actual):return [{'code':'SOURCE_FLOW_PAGE_COUNT'}]
        for page_index in range(len(source)):
            a=[o.get_bounds() for o in source[page_index].get_objects() if o.type==3]
            b=[o.get_bounds() for o in actual[page_index].get_objects() if o.type==3]
            if len(a)!=len(b):
                failures.append({'code':'SOURCE_IMAGE_PAGE_CHANGED','page':page_index,'source_count':len(a),'actual_count':len(b)});continue
            def column(rect):
                center=(rect[0]+rect[2])/2
                matches=[i for i,(left,right) in enumerate(columns[page_index%2]) if left-1<=center<=right+1]
                return matches[0] if len(matches)==1 else None
            used=set()
            from .native_source_flow_frames import corrected_crop_bounds
            for ordinal,(left,right) in enumerate(zip(a,b)):
                target=ordinal
                if frame_binding:
                    corrected=corrected_crop_bounds(left,frame_binding['source_crops'],b)
                    if corrected:
                        left,target,proof=corrected;right=b[target]
                        frame_binding.setdefault('verified_pdf_crop_occurrences',[]).append({'page':page_index,'source_ordinal':ordinal,'actual_ordinal':target,'source_display_bounds':list(left),'actual_display_bounds':list(right),'display_delta_points':[round(y-x,3) for x,y in zip(left,right)],'source_flow':[page_index,column(left)],'actual_flow':[page_index,column(right)],**proof})
                if target in used:failures.append({'code':'SOURCE_IMAGE_OCCURRENCE_REUSED','page':page_index,'ordinal':target})
                used.add(target)
                source_col,actual_col=column(left),column(right)
                if source_col!=actual_col or max(abs((left[i+2]-left[i])-(right[i+2]-right[i])) for i in (0,1))>.5:
                    failures.append({'code':'SOURCE_IMAGE_COLUMN_OR_FRAME_CHANGED','page':page_index,'ordinal':ordinal,'source_column':source_col,'actual_column':actual_col,'source_bounds':list(left),'actual_bounds':list(right)})
                elif frame_binding:
                    from .native_image_probe import matching_source_frame
                    anchored=matching_source_frame(left,page_index,frame_binding)
                    candidates=[anchored] if anchored else [f for f in frame_binding.get('source_frames',[]) if all(
                        abs(f['frame_points'][i]-(left[i+2]-left[i]))<=.5 for i in (0,1))]
                    if len(candidates)==1:
                        frame_binding.setdefault('verified_pdf_occurrences',[]).append({
                            **candidates[0],'page':page_index,'source_ordinal':ordinal,
                            'actual_ordinal':target,'source_bounds':list(left),'actual_bounds':list(right),
                            'source_flow':[page_index,source_col],'actual_flow':[page_index,actual_col]})
    return failures
