/* $path_delays("list", module): sets the path delays of the module's cells from a list made by sdf_to_list.py.
 * It stops the simulation if a line has no matching path, so no delay can go missing silently. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vpi_user.h>

#define SLOTS (1u << 20)
struct cell { char *name; vpiHandle handle; };
static struct cell *table;

static struct cell *find(const char *name)
{
    unsigned h = 5381;
    for (const char *c = name; *c; c++) h = h * 33 ^ (unsigned char)*c;
    for (h %= SLOTS; table[h].name && strcmp(table[h].name, name); h = (h + 1) % SLOTS) ;
    return &table[h];
}

static int set_path(vpiHandle cell, const char *in, const char *out, double rise, double fall)
{
    int found = 0;
    vpiHandle path, list = vpi_iterate(vpiModPath, cell);
    while (list && (path = vpi_scan(list))) {
        char name[64];
        snprintf(name, sizeof name, "%s", vpi_get_str(vpiName, vpi_handle(vpiExpr, vpi_handle(vpiModPathIn, path))));
        if (strcmp(name, in)) continue;
        if (strcmp(vpi_get_str(vpiName, vpi_handle(vpiExpr, vpi_handle(vpiModPathOut, path))), out)) continue;
        s_vpi_time time[2] = {{0}};
        s_vpi_delay delay = {0};
        time[0].type = time[1].type = vpiScaledRealTime;
        time[0].real = rise;
        time[1].real = fall;
        delay.da = time;
        delay.no_of_delays = 2;
        delay.time_type = vpiScaledRealTime;
        vpi_put_delays(path, &delay);
        found++;
    }
    return found;
}

static PLI_INT32 path_delays(PLI_BYTE8 *data)
{
    vpiHandle args = vpi_iterate(vpiArgument, vpi_handle(vpiSysTfCall, 0));
    s_vpi_value value = {vpiStringVal};
    vpi_get_value(vpi_scan(args), &value);
    FILE *file = fopen(value.value.str, "r");
    vpiHandle cell, cells = vpi_iterate(vpiModule, vpi_scan(args));
    char name[256], in[64], out[64];
    double rise, fall;
    long lines = 0, paths = 0, missing = 0, count = 0;
    (void)data;
    table = calloc(SLOTS, sizeof *table);
    while (cells && (cell = vpi_scan(cells))) {
        const char *text = vpi_get_str(vpiName, cell);
        while (*text == '\\') text++;
        struct cell *slot = find(text);
        slot->name = strdup(text);
        slot->handle = cell;
        count++;
    }
    while (file && fscanf(file, "%255s %63s %63s %lf %lf", name, in, out, &rise, &fall) == 5) {
        struct cell *slot = find(name);
        int found = slot->name ? set_path(slot->handle, in, out, rise, fall) : 0;
        lines++;
        paths += found;
        if (!found && missing++ < 5) vpi_printf("path_delays: no path %s %s -> %s\n", name, in, out);
    }
    vpi_printf("path_delays: %ld cells, %ld lines, %ld paths set, %ld lines without a path\n", count, lines, paths, missing);
    if (!lines || missing) vpi_control(vpiFinish, 1);
    return 0;
}

static void setup(void)
{
    s_vpi_systf_data task = {vpiSysTask, 0, "$path_delays", path_delays, 0, 0, 0};
    vpi_register_systf(&task);
}

void (*vlog_startup_routines[])(void) = {setup, 0};
