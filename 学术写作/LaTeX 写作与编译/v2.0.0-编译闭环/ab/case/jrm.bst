ENTRY
  { address
    author
    booktitle
    chapter
    doi
    edition
    editor
    howpublished
    institution
    journal
    key
    month
    note
    number
    organization
    pages
    publisher
    school
    series
    title
    type
    volume
    year
  }
  {}
  { label }

% Minimal jrm bibliography style (illustrative; not the publisher's official .bst).
FUNCTION {output.bibitem} { newline$ "\bibitem{" write$ cite$ write$ "}" write$ newline$ "" before.all 'output.state := }

FUNCTION {fin.entry} { add.period$ write$ newline$ }

FUNCTION {article}
{ output.bibitem
  author empty$ 'skip$ { author "author" output.nonnull } if$
  format.title "title" output.check
  journal "journal" output.check
  year "year" output.check
  fin.entry
}

FUNCTION {default.type} { article }
READ
ITERATE {call.type$}
