"""Fill all native sample slots and separate NEW teacher answers from student ZIP."""
import argparse
import json
from pathlib import Path

from services.reference_layout.native_fill import build_student, build_teacher


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',required=True)
    parser.add_argument('--content',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=True)
    if (output/'student.docx').exists():
        raise ValueError('Use a new output directory; never overwrite a prior sample')
    content=json.loads(Path(args.content).read_text())
    report=build_student(Path(args.source),content,output/'student.docx')
    build_teacher(content,output/'teacher-answers.docx')
    print(json.dumps({'changed_slots':len(report['replaced_content_slots']),
                      'new_images':len(report['new_figures'])}))


if __name__=='__main__':
    main()
