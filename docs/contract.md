\# Code contract



The contract is Section 7 of HPF\_Team\_Plan.pdf, unchanged, except:



\- make\_kernel(3) returns the spec kernel 0 -1 0 / -1 4 -1 / 0 -1 0 (decision D4).

\- For odd k >= 5 (the bonus): all -1, centre = k\*k - 1.

\- load\_gray (common/image\_io.h) converts every image to gray by hand: gray = (77\*R + 150\*G + 29\*B) >> 8, alpha ignored. stb only decodes the file. (This replaces decision D3, "stb converts to gray".)

\- Free every image with free\_image(), never stbi\_image\_free(). The memory comes from new\[].

\- Sequential timing uses omp\_get\_wtime.

\- Never include omp.h in common/ files.

\- Always put #include "image\_io.h" FIRST in each program.

\- MPI: if rank 0 cannot load the image or k is invalid, it broadcasts W = 0 as an error flag, and every rank exits cleanly.

