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
% This is a deliberately small, syntactically valid BibTeX style. It emits
% author, title, journal, volume, number, pages, year and doi for @article, and
% author, title, howpublished and year for @misc.

FUNCTION {output.bibitem}
{ newline$
  "\bibitem{" write$
  cite$ write$
  "}" write$
  newline$
}

FUNCTION {fin.entry}
{ ". " write$
  newline$
}

FUNCTION {article}
{ output.bibitem
  author empty$
    { "Anonymous" write$ }
    { author write$ }
  if$
  ". " write$
  title write$
  ". " write$
  journal write$
  volume empty$
    'skip$
    { " " write$ volume write$ }
  if$
  number empty$
    'skip$
    { "(" write$ number write$ ")" write$ }
  if$
  pages empty$
    'skip$
    { ", " write$ pages write$ }
  if$
  ", " write$
  year write$
  doi empty$
    'skip$
    { ". doi:" write$ doi write$ }
  if$
  fin.entry
}

FUNCTION {misc}
{ output.bibitem
  author empty$
    { "Anonymous" write$ }
    { author write$ }
  if$
  ". " write$
  title write$
  howpublished empty$
    'skip$
    { ". " write$ howpublished write$ }
  if$
  ", " write$
  year write$
  fin.entry
}

FUNCTION {default.type} { misc }

READ
ITERATE {call.type$}
