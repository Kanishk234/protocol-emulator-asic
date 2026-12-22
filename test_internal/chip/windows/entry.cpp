#include <Python.h>
#include <embed.h>
extern "C" {
PyObject *PyInit_simulator(void);
void _embed_init_python();
void _embed_sim_cleanup();
int _embed_sim_init(int, char const *const *);
void _embed_sim_event(const char *);
void embed_init_python() {
    if (PyImport_AppendInittab("cocotb.simulator", PyInit_simulator)) abort();
    _embed_init_python();
}
void embed_sim_cleanup() { _embed_sim_cleanup(); }
int embed_sim_init(int argc, char const *const *argv) { return _embed_sim_init(argc,argv); }
void embed_sim_event(const char *m) { _embed_sim_event(m); }
}
