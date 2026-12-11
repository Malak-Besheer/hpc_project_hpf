# Run from repository root: make -C build [seq|omp|mpi|all]
CXX = g++
MPICXX = mpic++
CPPFLAGS = -I../common -I../third_party
CXXFLAGS = -O2 -std=c++11
OMPFLAGS = -fopenmp
HEADERS = ../common/hpf.h ../common/image_io.h ../third_party/stb_image.h ../third_party/stb_image_write.h

.PHONY: all seq omp mpi test clean
all: seq omp mpi
seq: hpf_seq
omp: hpf_omp
mpi: hpf_mpi
test: all hpf_tests
	cd .. && ./build/hpf_tests

hpf_seq: ../seq/hpf_seq.cpp $(HEADERS)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(OMPFLAGS) $< -o $@

hpf_omp: ../omp/hpf_omp.cpp $(HEADERS)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(OMPFLAGS) $< -o $@

hpf_mpi: ../mpi/hpf_mpi.cpp $(HEADERS)
	$(MPICXX) $(CPPFLAGS) $(CXXFLAGS) $< -o $@

hpf_tests: ../tests/hpf_tests.cpp $(HEADERS)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $< -o $@

clean:
	rm -f hpf_seq hpf_omp hpf_mpi hpf_tests
