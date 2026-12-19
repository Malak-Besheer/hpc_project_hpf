// demo.cpp - menu for showing the HPF project (sequential / OpenMP / MPI).
// It only starts the three real programs and reads their RESULT lines.
// Build the whole solution first (Release | x64), then run this project.

#include <windows.h>
#include <shellapi.h>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <vector>
#include <sstream>
#include <algorithm>
using namespace std;

string root;       // repo root
string binDir;     // where hpf_seq.exe, hpf_omp.exe, hpf_mpi.exe are
string outDir;     // tmp_demo_output (ignored by git)

struct Photo { const char* name; const char* path; };
const Photo photos[] = {
    { "Kodak photo 768x512",            "images\\real\\kodak\\kodim23.png" },
    { "Lena 512x512",                   "benchmark\\lena_512x512.png" },
    { "Lena 1920x1080 (HD)",            "benchmark\\lena_1920x1080.png" },
    { "Lena 4096x4096 (big)",           "benchmark\\lena_4096x4096.png" },
    { "Lena 1001x777 (odd size)",       "benchmark\\lena_1001x777_odd.png" },
    { "Synthetic step-edge pattern",    "images\\synthetic\\patterns\\pattern_step_edge.png" },
};
const int NPHOTOS = sizeof(photos) / sizeof(photos[0]);

bool exists(const string& p) { return GetFileAttributesA(p.c_str()) != INVALID_FILE_ATTRIBUTES; }

bool findRoot() {
    char buf[MAX_PATH];
    GetModuleFileNameA(NULL, buf, MAX_PATH);
    string p = buf;
    for (int i = 0; i < 8; i++) {
        size_t s = p.find_last_of("\\/");
        if (s == string::npos) break;
        p = p.substr(0, s);
        if (exists(p + "\\common\\hpf.h")) { root = p; return true; }
    }
    char cwd[MAX_PATH]; GetCurrentDirectoryA(MAX_PATH, cwd);
    p = cwd;
    for (int i = 0; i < 8; i++) {
        if (exists(p + "\\common\\hpf.h")) { root = p; return true; }
        size_t s = p.find_last_of("\\/");
        if (s == string::npos) break;
        p = p.substr(0, s);
    }
    return false;
}

bool findBinaries() {
    const char* c[] = { "\\build\\x64\\Release", "\\build\\x64\\Debug", "\\build" };
    for (int i = 0; i < 3; i++)
        if (exists(root + c[i] + "\\hpf_seq.exe") && exists(root + c[i] + "\\hpf_omp.exe") &&
            exists(root + c[i] + "\\hpf_mpi.exe")) { binDir = root + c[i]; return true; }
    return false;
}

int askInt(const string& q, int def, int lo, int hi) {
    for (;;) {
        cout << q << " (Enter = " << def << "): ";
        string s; getline(cin, s);
        if (s.empty()) return def;
        int v = atoi(s.c_str());
        if (v >= lo && v <= hi) return v;
        cout << "  enter a number from " << lo << " to " << hi << endl;
    }
}

int askKernel(int def) {
    for (;;) {
        int k = askInt("Kernel size (odd number: 3, 5, 7, 9 ...)", def, 3, 99);
        if (k % 2 == 1) return k;
        cout << "  k must be odd" << endl;
    }
}

string choosePhoto() {
    cout << "\nChoose a photo:\n";
    for (int i = 0; i < NPHOTOS; i++) cout << "  " << i + 1 << ") " << photos[i].name << endl;
    cout << "  " << NPHOTOS + 1 << ") Any other image (type its path)\n";
    int c = askInt("Photo number", 1, 1, NPHOTOS + 1);
    if (c <= NPHOTOS) return root + "\\" + photos[c - 1].path;
    cout << "Path: ";
    string s; getline(cin, s);
    return s;
}

// runs a command, echoes its output, returns the output text
string run(const string& cmd) {
    cout << "> " << cmd << endl;
    string full = "\"" + cmd + " 2>&1\"";
    FILE* f = _popen(full.c_str(), "r");
    string out;
    if (!f) { cout << "could not start the program\n"; return out; }
    char line[512];
    while (fgets(line, sizeof line, f)) { out += line; cout << line; }
    _pclose(f);
    return out;
}

// RESULT,<mode>,W,H,k,workers,compute_ms,total_ms -> compute_ms
double computeMs(const string& out) {
    size_t p = out.find("RESULT,");
    if (p == string::npos) return -1;
    int commas = 0; size_t i = p;
    while (i < out.size() && commas < 6) if (out[i++] == ',') commas++;
    return atof(out.c_str() + i);
}


string seqCmd(const string& in, const string& out, int k) {
    return "\"" + binDir + "\\hpf_seq.exe\" \"" + in + "\" \"" + out + "\" " + to_string(k);
}
string ompCmd(const string& in, const string& out, int k, int t, const string& sched) {
    return "\"" + binDir + "\\hpf_omp.exe\" \"" + in + "\" \"" + out + "\" " + to_string(k) + " " +
           to_string(t) + " " + sched;
}
string mpiCmd(const string& in, const string& out, int k, int p) {
    return "mpiexec -n " + to_string(p) + " \"" + binDir + "\\hpf_mpi.exe\" \"" + in + "\" \"" + out +
           "\" " + to_string(k);
}

string readAll(const string& p) {
    ifstream f(p, ios::binary);
    return string((istreambuf_iterator<char>(f)), istreambuf_iterator<char>());
}
void openFile(const string& p) { ShellExecuteA(NULL, "open", p.c_str(), NULL, NULL, SW_SHOWNORMAL); }

void showResult(const string& in, const string& out) {
    cout << "Output saved: " << out << endl;
    openFile(in); openFile(out);
}
void doSeq() {
    string in = choosePhoto(); int k = askKernel(3);
    string o = outDir + "\\seq.png";
    run(seqCmd(in, o, k));
    showResult(in, o);
}
void doOmp() {
    string in = choosePhoto(); int k = askKernel(3);
    int t = askInt("Threads (any number you like)", 4, 1, 256);
    string o = outDir + "\\omp.png";
    run(ompCmd(in, o, k, t, "static"));
    showResult(in, o);
}
void doMpi() {
    string in = choosePhoto(); int k = askKernel(3);
    int p = askInt("MPI processes (any number you like)", 4, 1, 64);
    string o = outDir + "\\mpi.png";
    run(mpiCmd(in, o, k, p));
    showResult(in, o);
}
void doCompare() {
    string in = choosePhoto(); int k = askKernel(3);
    int w = askInt("Threads and processes (any number you like)", 4, 1, 64);
    string os = outDir + "\\cmp_seq.png", oo = outDir + "\\cmp_omp.png", om = outDir + "\\cmp_mpi.png";
    cout << endl;
    double ts = computeMs(run(seqCmd(in, os, k)));
    double to = computeMs(run(ompCmd(in, oo, k, w, "static")));
    double tm = computeMs(run(mpiCmd(in, om, k, w)));
    string a = readAll(os), b = readAll(oo), c = readAll(om);
    cout << "\n===== COMPARISON (compute time) =====\n";
    printf("Sequential        : %10.3f ms\n", ts);
    printf("OpenMP (%2d thr)   : %10.3f ms   speedup %.2fx\n", w, to, ts / to);
    printf("MPI    (%2d proc)  : %10.3f ms   speedup %.2fx\n", w, tm, ts / tm);
    cout << "OpenMP output identical to sequential: " << (!a.empty() && a == b ? "YES" : "NO") << endl;
    cout << "MPI    output identical to sequential: " << (!a.empty() && a == c ? "YES" : "NO") << endl;
}


// ---- run every image of a folder tree with several kernels ----
void collect(const string& dir, vector<string>& files) {
    WIN32_FIND_DATAA fd;
    HANDLE h = FindFirstFileA((dir + "\\*").c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE) return;
    do {
        string n = fd.cFileName;
        if (n == "." || n == "..") continue;
        string full = dir + "\\" + n;
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) collect(full, files);
        else {
            string l = n; transform(l.begin(), l.end(), l.begin(), ::tolower);
            size_t d = l.find_last_of('.');
            string ext = d == string::npos ? "" : l.substr(d);
            if (ext == ".png" || ext == ".jpg" || ext == ".jpeg" || ext == ".bmp") files.push_back(full);
        }
    } while (FindNextFileA(h, &fd));
    FindClose(h);
}
string quiet(const string& cmd) {           // run without echo, return output
    FILE* f = _popen(("\"" + cmd + " 2>&1\"").c_str(), "r");
    string out; char line[512];
    if (!f) return out;
    while (fgets(line, sizeof line, f)) out += line;
    _pclose(f);
    return out;
}
void doFolder() {
    cout << "Which images?  real / synthetic / both  (Enter = both): ";
    string w; getline(cin, w);
    vector<string> files;
    if (w != "synthetic") collect(root + "\\images\\real", files);
    if (w != "real") collect(root + "\\images\\synthetic", files);
    sort(files.begin(), files.end());
    cout << "Kernel sizes, separated by spaces (Enter = 3 5 9): ";
    string ln; getline(cin, ln);
    vector<int> ks; { stringstream ss(ln); int k; while (ss >> k) if (k >= 3 && k % 2) ks.push_back(k); }
    if (ks.empty()) { ks.push_back(3); ks.push_back(5); ks.push_back(9); }
    int wk = askInt("Threads and processes (any number you like)", 4, 1, 64);
    string base = outDir + "\\all_images";
    CreateDirectoryA(base.c_str(), NULL);
    ofstream csv(base + "\\times.csv");
    csv << "image,k,seq_ms,omp_ms,mpi_ms,omp_same,mpi_same\n";
    string tmpO = base + "\\_omp.png", tmpM = base + "\\_mpi.png";
    printf("\n%-34s %2s | %9s | %9s %6s | %9s %6s | same\n", "image", "k", "seq ms", "omp ms", "x", "mpi ms", "x");
    for (size_t ki = 0; ki < ks.size(); ki++) {
        int k = ks[ki];
        string kd = base + "\\k" + to_string(k); CreateDirectoryA(kd.c_str(), NULL);
        for (size_t i = 0; i < files.size(); i++) {
            string name = files[i].substr(files[i].find_last_of('\\') + 1);
            string sub = files[i].find("\\synthetic\\") != string::npos ? "synth_" : "real_";
            string o = kd + "\\" + sub + name.substr(0, name.find_last_of('.')) + ".png";
            double ts = computeMs(quiet(seqCmd(files[i], o, k)));
            double to = computeMs(quiet(ompCmd(files[i], tmpO, k, wk, "static")));
            double tm = computeMs(quiet(mpiCmd(files[i], tmpM, k, wk)));
            string a = readAll(o);
            bool so = !a.empty() && a == readAll(tmpO), sm = !a.empty() && a == readAll(tmpM);
            string shown = name.size() > 34 ? name.substr(0, 34) : name;
            printf("%-34s %2d | %9.3f | %9.3f %5.2fx | %9.3f %5.2fx | %s\n", shown.c_str(), k, ts,
                   to, to > 0 ? ts / to : 0, tm, tm > 0 ? ts / tm : 0, tm < 0 ? (so ? "omp yes, MPI refused: too many processes for this tiny image" : "NO") : (so && sm ? "yes" : "NO"));
            csv << "\"" << name << "\"" << "," << k << "," << ts << "," << to << "," << tm << "," << so << "," << sm << "\n";
        }
    }
    csv.close();
    DeleteFileA(tmpO.c_str()); DeleteFileA(tmpM.c_str());
    cout << "\nOutputs saved in: " << base << "\\k3, k5 ... (one folder per kernel)\n"
         << "Times saved in:   " << base << "\\times.csv\n";
    openFile(base);
}

int main() {
    if (!findRoot()) { cout << "Cannot find the repo root (common\\hpf.h).\n"; return 1; }
    if (!findBinaries()) {
        cout << "hpf_seq.exe / hpf_omp.exe / hpf_mpi.exe not found.\n"
                "Build the solution first: build\\visual_studio\\HPF.sln  (Release | x64).\n";
        cin.get(); return 1;
    }
    outDir = root + "\\tmp_demo_output";
    CreateDirectoryA(outDir.c_str(), NULL);

    cout << "Output images are saved in: " << outDir << endl;
    for (;;) {
        cout << "\n===== High Pass Filter demo =====\n"
                "  seq     run sequential\n"
                "  omp     run OpenMP\n"
                "  mpi     run MPI\n"
                "  all     compare sequential, OpenMP and MPI on one photo\n"
                "  folder  run every image in the real/synthetic folders with several kernels\n"
                "  exit\n"
                "Choice: ";
        string c; getline(cin, c);
        if (!cin) break;
        transform(c.begin(), c.end(), c.begin(), ::tolower);
        cout << endl;
        if (c == "exit" || c == "0") break;
        else if (c == "seq") doSeq();
        else if (c == "omp") doOmp();
        else if (c == "mpi") doMpi();
        else if (c == "all") doCompare();
        else if (c == "folder") doFolder();
        else cout << "Type one of: seq, omp, mpi, all, folder, exit\n";
    }
    return 0;
}
