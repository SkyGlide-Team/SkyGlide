using System;
using System.Collections.Generic;
using System.IO;
using System.Globalization;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;

internal static class PracticeBoard
{
    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length != 2 || (args[0] != "Standard" && args[0] != "Alternate" &&
            args[0] != "VisualUnique" && args[0] != "VisualDuplicate"))
            return 2;

        string layout = args[0];
        if (layout.StartsWith("Visual", StringComparison.Ordinal))
            return RunVisualBoard(layout, args[1]);
        string evidencePath = Path.GetFullPath(args[1]);
        var names = new HashSet<string>(StringComparer.Ordinal);
        string route = null;
        var panel = new StackPanel { Margin = new Thickness(22) };
        var window = new Window
        {
            Title = "SkyGlide Practice Board - " + layout,
            Width = 560, Height = 390, Content = panel,
            WindowStartupLocation = WindowStartupLocation.CenterScreen
        };
        Add(panel, new TextBox { Text = "SkyGlide Practice Board", FontSize = 22, IsReadOnly = true },
            "SkyGlide Practice Board", "PracticeBoardMarker");

        var menu = MakeButton("Open actions menu", "PracticeOpenMenu");
        var toolbar = MakeButton("New folder from toolbar", "PracticeToolbarNew");
        if (layout == "Alternate")
        {
            panel.Children.Add(toolbar);
            panel.Children.Add(menu);
        }
        else
        {
            panel.Children.Add(menu);
            panel.Children.Add(toolbar);
        }
        var fromMenu = MakeButton("New folder from menu", "PracticeMenuNew");
        fromMenu.Visibility = Visibility.Collapsed;
        panel.Children.Add(fromMenu);

        var editor = new StackPanel { Visibility = Visibility.Collapsed };
        panel.Children.Add(editor);
        var field = new TextBox();
        Add(editor, field, "Folder name", "PracticeFolderName");
        var save = MakeButton("Save practice folder", "PracticeSave");
        editor.Children.Add(save);
        var result = new TextBox { Text = "No folder created", IsReadOnly = true };
        Add(panel, result, "Practice result", "PracticeResult");

        Action<string> showEditor = selectedRoute =>
        {
            route = selectedRoute;
            field.Text = "";
            fromMenu.Visibility = Visibility.Collapsed;
            editor.Visibility = Visibility.Visible;
        };
        menu.Click += (sender, e) => fromMenu.Visibility = Visibility.Visible;
        fromMenu.Click += (sender, e) => showEditor("menu");
        toolbar.Click += (sender, e) => showEditor("toolbar");
        save.Click += (sender, e) =>
        {
            string value = field.Text.Trim();
            if (String.IsNullOrEmpty(value) || route == null || names.Contains(value))
                return;
            string record = new JavaScriptSerializer().Serialize(
                new { name = value, route = route, count = names.Count + 1 });
            File.AppendAllText(evidencePath, record + Environment.NewLine);
            names.Add(value);
            result.Text = "Folder created: " + value;
            editor.Visibility = Visibility.Collapsed;
            route = null;
        };
        return new Application().Run(window);
    }

    private static int RunVisualBoard(string layout, string outputPath)
    {
        // A drawing without an automation peer lets the probe exercise the
        // case where there are visible labels and no corresponding UIA controls.
        var content = new VisualBoard(layout == "VisualDuplicate");
        var window = new Window
        {
            Title = "SkyGlide Practice Board - " + layout,
            Width = 760, Height = 480, ResizeMode = ResizeMode.NoResize,
            WindowStartupLocation = WindowStartupLocation.CenterScreen,
            Content = content
        };
        if (Path.GetExtension(outputPath).Equals(".png", StringComparison.OrdinalIgnoreCase))
        {
            window.ContentRendered += (sender, e) =>
            {
                var bitmap = new RenderTargetBitmap((int)Math.Ceiling(content.ActualWidth),
                    (int)Math.Ceiling(content.ActualHeight), 96, 96, PixelFormats.Pbgra32);
                bitmap.Render(content);
                var encoder = new PngBitmapEncoder();
                encoder.Frames.Add(BitmapFrame.Create(bitmap));
                using (var output = new FileStream(outputPath, FileMode.CreateNew))
                    encoder.Save(output);
            };
        }
        return new Application().Run(window);
    }

    private sealed class VisualBoard : FrameworkElement
    {
        private readonly bool duplicate;

        public VisualBoard(bool duplicate)
        {
            this.duplicate = duplicate;
        }

        protected override void OnRender(DrawingContext d)
        {
            d.DrawRectangle(new SolidColorBrush(Color.FromRgb(240, 245, 250)), null,
                new Rect(0, 0, ActualWidth, ActualHeight));
            Label(d, "Folder tools", 36, 34, 32, Brushes.Black);
            Label(d, "Choose an action for the current practice workspace.", 36, 98, 19, Brushes.Black);
            Tile(d, "New folder", 42, 160, Color.FromRgb(24, 114, 175));
            Tile(d, "Open folder", 395, 160, Color.FromRgb(70, 79, 96));
            Tile(d, duplicate ? "New folder" : "Rename folder", 42, 284,
                duplicate ? Color.FromRgb(24, 114, 175) : Color.FromRgb(70, 79, 96));
            Tile(d, "Folder settings", 395, 284, Color.FromRgb(70, 79, 96));
        }

        private static void Tile(DrawingContext d, string title, double x, double y, Color color)
        {
            d.DrawRoundedRectangle(new SolidColorBrush(color), null, new Rect(x, y, 275, 80), 8, 8);
            Label(d, title, x + 22, y + 22, 24, Brushes.White);
        }

        private static void Label(DrawingContext d, string text, double x, double y, double size, Brush color)
        {
            d.DrawText(new FormattedText(text, CultureInfo.GetCultureInfo("en-US"),
                FlowDirection.LeftToRight, new Typeface("Segoe UI"), size, color, 1.0), new Point(x, y));
        }
    }

    private static Button MakeButton(string name, string id)
    {
        var button = new Button { Content = name, Height = 32 };
        Annotate(button, name, id);
        return button;
    }

    private static void Add(Panel parent, FrameworkElement element, string name, string id)
    {
        Annotate(element, name, id);
        parent.Children.Add(element);
    }

    private static void Annotate(FrameworkElement element, string name, string id)
    {
        AutomationProperties.SetName(element, name);
        AutomationProperties.SetAutomationId(element, id);
        element.Margin = new Thickness(0, 4, 0, 4);
    }
}
