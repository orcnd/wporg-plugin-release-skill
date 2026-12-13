# Notes on the eval runs

- Iteration 1: two runs (fix-seeded-plugin with_skill, review-email-reply without_skill) were cut off by the
  account usage limit, so the Sonnet grader returned nothing for them. They were graded by hand from the files
  the runs left behind; each grading.json says so. The with_skill run had finished all fixes and was cut off
  during an optional Playground test. The without_skill run had finished the code fixes but never wrote
  reply.txt, so its reply assertion fails for that reason.
- Iteration 2 re-ran only fix-seeded-plugin with_skill after the SKILL.md change. The other with_skill runs and
  all without_skill runs are copies of iteration 1 (those parts of the skill did not change).
- svn-release-script does not separate the configurations: Sonnet without the skill also wrote a correct
  release.sh. It stays as a regression check of the bundled svn_release.sh path.
