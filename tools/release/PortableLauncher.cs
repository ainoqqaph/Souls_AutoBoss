using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class PortableLauncher
{
    [STAThread]
    private static int Main(string[] args)
    {
        try
        {
            bool selfTest = args.Length == 1 && args[0] == "--self-test";
            if (args.Length > 0 && !selfTest)
                throw new ArgumentException("Unknown argument. Use --self-test or run without arguments.");

            string root = Path.Combine(AppDomain.CurrentDomain.BaseDirectory,
                @"mumu-auto-runner-app\mumu-auto-runner");
            string script = Path.Combine(root, selfTest ? @"tools\Self-Test.ps1" :
                @"tools\MuMuAutoRunner-Settings.ps1");
            if (!File.Exists(script))
                throw new FileNotFoundException("Extract the entire ZIP before starting SoulsAutoRunner.", script);

            var start = new ProcessStartInfo
            {
                FileName = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe"),
                Arguments = "-STA -NoProfile -ExecutionPolicy Bypass -File \"" + script + "\"",
                WorkingDirectory = root,
                UseShellExecute = false,
                CreateNoWindow = !selfTest
            };
            using (Process child = Process.Start(start))
            {
                child.WaitForExit();
                if (child.ExitCode != 0 && !selfTest)
                    throw new InvalidOperationException("The control panel exited with code " + child.ExitCode + ".");
                return child.ExitCode;
            }
        }
        catch (Exception error)
        {
            MessageBox.Show(error.Message, "SoulsAutoRunner", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
