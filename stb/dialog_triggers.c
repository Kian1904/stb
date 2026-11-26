static void
act_appmap_navigate (int target_page, const char *target_title)
{
  GtkWidget *nb = GTK_WIDGET (notebook);
  GtkWidget *win = gtk_widget_get_toplevel (GTK_WIDGET (nb));
  gint n = gtk_notebook_get_n_pages (GTK_NOTEBOOK (nb));
  if (target_page < 0 || target_page >= n)
    return;
  if (target_title)
    gtk_window_set_title (GTK_WINDOW (win), target_title);
  gtk_notebook_set_current_page (GTK_NOTEBOOK (nb), target_page);
  say ("navigate: screen %d (%s)", target_page, target_title ? target_title : "");
}

/* Called from the dispatcher before the generic say() fallback. */
/* IDs embed the label in snake case (i_i0_4_create_folder4); normalize
 * both sides to lowercase alphanumerics before comparing. */
/* Normalize a string to lowercase alphanumerics only (caller g_free's). */
static char *
stb_norm_str (const char *s)
{
  GString *g = g_string_sized_new (64);
  const char *p;
  for (p = s; p && *p; p++)
    {
      if (g_ascii_isalnum ((guchar) *p))
        g_string_append_c (g, g_ascii_tolower (*p));
    }
  return g_string_free (g, FALSE);
}

static gboolean
stb_try_dialog_trigger (const char *id)
{
  gsize n = sizeof (stb_dialog_triggers) / sizeof (stb_dialog_triggers[0]);
  gsize i;
  if (!id)
    return FALSE;
  for (i = 0; i < n; i++)
    {
      char *nl = stb_norm_str (stb_dialog_triggers[i].label);
      char *ni = stb_norm_str (id);
      gboolean hit = (stb_dialog_triggers[i].label
                      && nl && *nl && ni
                      && g_strstr_len (ni, -1, nl) != NULL);
      g_free (nl);
      g_free (ni);
      if (hit)
        {
          act_appmap_navigate (stb_dialog_triggers[i].to,
                               stb_dialog_triggers[i].title);
          return TRUE;
        }
    }
  return FALSE;
}
