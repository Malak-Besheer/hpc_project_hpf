\# Code contract

The contract is Section 7 of HPF\_Team\_Plan.pdf, unchanged, except:

\- make\_kernel(3) returns the spec kernel 0 -1 0 / -1 4 -1 / 0 -1 0 (decision D4).

\- For odd k >= 5 (the bonus): all -1, centre k\*k - 1.

\- Sequential timing uses std::chrono (not omp\_get\_wtime)

\- Never include omp.h in common/ files

\- Always put #include "image\_io.h" FIRST in each program

\- MPI: if rank 0 cannot load the image or k is invalid, it broadcasts W = 0 as an error flag, and every rank exits cleanly

