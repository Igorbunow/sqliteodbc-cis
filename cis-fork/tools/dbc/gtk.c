#include "dbc.h"
#include <gtk/gtk.h>
#include <string.h>

enum { CHECK, TABLE, COLUMN };

static void message(GtkWindow *owner, GtkMessageType kind, const char *text)
{
    GtkWidget *dlg = gtk_message_dialog_new(owner, GTK_DIALOG_MODAL, kind,
                                            GTK_BUTTONS_OK, "%s", text);
    gtk_dialog_run(GTK_DIALOG(dlg));
    gtk_widget_destroy(dlg);
}

static char *choose(GtkWindow *owner, const char *source)
{
    GtkWidget *dlg = gtk_file_chooser_dialog_new(
        source ? "Сохранить новую копию DBC" : "Открыть исходный DBC", owner,
        source ? GTK_FILE_CHOOSER_ACTION_SAVE : GTK_FILE_CHOOSER_ACTION_OPEN,
        "Отмена", GTK_RESPONSE_CANCEL, source ? "Сохранить" : "Открыть",
        GTK_RESPONSE_ACCEPT, NULL);
    GtkFileChooser *picker = GTK_FILE_CHOOSER(dlg);
    GtkFileFilter *filter = gtk_file_filter_new();
    gtk_file_filter_set_name(filter, "Capture CIS (*.DBC)");
    gtk_file_filter_add_pattern(filter, "*.[dD][bB][cC]");
    gtk_file_chooser_add_filter(picker, filter);
    if (source) {
        char *folder = g_path_get_dirname(source);
        char *base = g_filename_display_basename(source);
        char *dot = strrchr(base, '.');
        if (dot) *dot = 0;
        char *name = g_strconcat(base, "_Integer64.DBC", NULL);
        gtk_file_chooser_set_current_folder(picker, folder);
        gtk_file_chooser_set_current_name(picker, name);
        g_free(name);
        g_free(base);
        g_free(folder);
    }
    char *path = NULL;
    if (gtk_dialog_run(GTK_DIALOG(dlg)) == GTK_RESPONSE_ACCEPT)
        path = gtk_file_chooser_get_filename(picker);
    gtk_widget_destroy(dlg);
    return path;
}

typedef struct {
    GtkListStore *store;
    GtkWidget *save;
    Document *doc;
    size_t checked;
} View;

static void check(View *v, GtkTreeIter *iter, size_t i, bool yes)
{
    Field *field = &v->doc->fields[i];
    if (yes != field->selected) {
        if (yes) ++v->checked;
        else --v->checked;
        field->selected = yes;
        gtk_list_store_set(v->store, iter, CHECK, (gboolean)yes, -1);
        gtk_widget_set_sensitive(v->save, v->checked != 0);
    }
}

static void toggle(GtkCellRendererToggle *cell, char *path, gpointer data)
{
    View *v = data;
    GtkTreeIter iter;
    (void)cell;
    if (gtk_tree_model_get_iter_from_string(GTK_TREE_MODEL(v->store), &iter, path)) {
        size_t i = (size_t)g_ascii_strtoull(path, NULL, 10);
        check(v, &iter, i, !v->doc->fields[i].selected);
    }
}

static void select_all(GtkButton *button, gpointer data)
{
    View *v = data;
    bool yes = GPOINTER_TO_INT(g_object_get_data(G_OBJECT(button), "select"));
    GtkTreeIter iter;
    GtkTreeModel *model = GTK_TREE_MODEL(v->store);
    gboolean ok = gtk_tree_model_get_iter_first(model, &iter);
    for (size_t i = 0; ok; ++i, ok = gtk_tree_model_iter_next(model, &iter))
        check(v, &iter, i, yes);
}

static void edit(Document *doc, const char *source)
{
    GtkWidget *dlg = gtk_dialog_new_with_buttons("Capture CIS — BIGINT", NULL, 0,
        "Отмена", GTK_RESPONSE_CANCEL, "Сохранить копию…", GTK_RESPONSE_ACCEPT, NULL);
    GtkWidget *panel = gtk_dialog_get_content_area(GTK_DIALOG(dlg));
    gtk_container_set_border_width(GTK_CONTAINER(panel), 10);
    gtk_box_set_spacing(GTK_BOX(panel), 8);
    char *path = g_filename_display_name(source);
    GtkWidget *label = gtk_label_new(path);
    g_free(path);
    gtk_label_set_ellipsize(GTK_LABEL(label), PANGO_ELLIPSIZE_MIDDLE);
    gtk_label_set_xalign(GTK_LABEL(label), 0);
    gtk_box_pack_start(GTK_BOX(panel), label, FALSE, FALSE, 0);
    label = gtk_label_new("Отметьте поля для замены на VARCHAR(20) в копии DBC.");
    gtk_label_set_xalign(GTK_LABEL(label), 0);
    gtk_label_set_line_wrap(GTK_LABEL(label), TRUE);
    gtk_box_pack_start(GTK_BOX(panel), label, FALSE, FALSE, 0);
    View v = {.doc = doc,
              .store = gtk_list_store_new(3, G_TYPE_BOOLEAN, G_TYPE_STRING, G_TYPE_STRING),
              .save = gtk_dialog_get_widget_for_response(GTK_DIALOG(dlg), GTK_RESPONSE_ACCEPT)};
    GtkWidget *list = gtk_tree_view_new_with_model(GTK_TREE_MODEL(v.store));
    g_object_unref(v.store);
    GtkCellRenderer *cell = gtk_cell_renderer_toggle_new();
    g_signal_connect(cell, "toggled", G_CALLBACK(toggle), &v);
    gtk_tree_view_insert_column_with_attributes(GTK_TREE_VIEW(list), -1, "", cell, "active", CHECK, NULL);
    for (int i = TABLE; i <= COLUMN; ++i) {
        GtkTreeViewColumn *col = gtk_tree_view_column_new_with_attributes(
            i == TABLE ? "Таблица" : "Поле BIGINT", gtk_cell_renderer_text_new(), "text", i, NULL);
        gtk_tree_view_column_set_expand(col, TRUE);
        gtk_tree_view_append_column(GTK_TREE_VIEW(list), col);
    }
    gtk_widget_set_sensitive(v.save, FALSE);
    for (size_t i = 0; i < doc->count; ++i) {
        GtkTreeIter it;
        gtk_list_store_insert_with_values(v.store, &it, -1, TABLE, doc->fields[i].table,
                                          COLUMN, doc->fields[i].column, -1);
        if (doc->count == 1) check(&v, &it, i, true);
    }
    GtkWidget *scroller = gtk_scrolled_window_new(NULL, NULL);
    gtk_scrolled_window_set_shadow_type(GTK_SCROLLED_WINDOW(scroller), GTK_SHADOW_IN);
    gtk_container_add(GTK_CONTAINER(scroller), list);
    gtk_box_pack_start(GTK_BOX(panel), scroller, TRUE, TRUE, 0);
    GtkWidget *buttons = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
    gtk_box_pack_start(GTK_BOX(panel), buttons, FALSE, FALSE, 0);
    for (int i = 1; i >= 0; --i) {
        GtkWidget *button = gtk_button_new_with_label(i ? "Выбрать все" : "Снять все");
        g_object_set_data(G_OBJECT(button), "select", GINT_TO_POINTER(i));
        g_signal_connect(button, "clicked", G_CALLBACK(select_all), &v);
        gtk_box_pack_start(GTK_BOX(buttons), button, FALSE, FALSE, 0);
    }
    gtk_window_set_default_size(GTK_WINDOW(dlg), 510, 345);
    gtk_widget_show_all(dlg);
    while (gtk_dialog_run(GTK_DIALOG(dlg)) == GTK_RESPONSE_ACCEPT) {
        char *target = choose(GTK_WINDOW(dlg), source);
        if (!target) continue;
        const char *err = dbc_save(doc, source, target);
        g_free(target);
        if (!err) {
            message(GTK_WINDOW(dlg), GTK_MESSAGE_INFO, "Копия DBC сохранена и проверена.");
            break;
        }
        message(GTK_WINDOW(dlg), GTK_MESSAGE_ERROR, err);
    }
    gtk_widget_destroy(dlg);
}

int main(int argc, char **argv)
{
    gtk_init(&argc, &argv);
    if (argc > 2) {
        message(NULL, GTK_MESSAGE_ERROR, "Open one DBC file at a time.");
        return 2;
    }
    char *source = argc == 2 ? g_canonicalize_filename(argv[1], NULL) : choose(NULL, NULL);
    if (!source) return 0;
    Document doc;
    const char *err = dbc_load(&doc, source);
    if (err) message(NULL, GTK_MESSAGE_ERROR, err);
    else if (!doc.count) message(NULL, GTK_MESSAGE_INFO, "Полей BIGINT нет. Копия не создана.");
    else edit(&doc, source);
    dbc_free(&doc);
    g_free(source);
    return err ? 1 : 0;
}
