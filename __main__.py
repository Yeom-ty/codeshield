"""Guard local review candidate. Independent review/signature remains required."""
import sys
HELP="""Guard local review candidate (unsigned distribution).
  checklist    Independent local reviewer notes (unsigned).
  preview      Exact committed content comparison (unsigned).
  packet       Create or independently replay a portable review packet (unsigned).
  blobs        Export exact original evidence after independent packet replay (unsigned).
  draft-scope  Propose exact changed scope (unsigned).
  changed-scope  Compare exact changed scope (unsigned evidence).
  signed-scope Require separately authorized reviewer signature, then compare local scope.
  selected     Check selected files at specified local commit (not complete scope).
Use COMMAND --help for arguments. No remote operations, deploy or approval transfer."""
def main():
 if len(sys.argv)<2 or sys.argv[1] in ('--help','-h'):
  print(HELP);return 0
 cmd=sys.argv.pop(1)
 if cmd=='checklist':from review_checklist import main as run
 elif cmd=='preview':from content_preview import main as run
 elif cmd=='packet':from review_packet import main as run
 elif cmd=='blobs':from review_blob_bundle import main as run
 elif cmd=='draft-scope':from draft_scope import main as run
 elif cmd=='changed-scope':from changed_scope import main as run
 elif cmd=='signed-scope':from signed_scope import main as run
 elif cmd=='selected':from commit_export import main as run
 else:print('Unknown command. Use --help.',file=sys.stderr);return 2
 return run()
if __name__=='__main__':raise SystemExit(main())
