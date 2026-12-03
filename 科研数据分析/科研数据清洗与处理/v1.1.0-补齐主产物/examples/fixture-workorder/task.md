# EXAMPLE task: workorder-driven row drop

EXAMPLE fixture, not an official case. The workorder carries a machine-readable
directive: drop rows whose `flag` equals `reject`. The parent version never reads
the workorder, so it keeps the rejected row; this version applies the directive.
