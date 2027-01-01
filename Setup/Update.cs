using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Windows.Forms;
using Microsoft.Win32.SafeHandles;

[assembly: AssemblyTitle("Install Duet Synth")]
[assembly: AssemblyCompany("Duet Lab")]
[assembly: AssemblyProduct("Duet Synth Setup")]
[assembly: AssemblyVersion("0.7.1.0")]

// The only executable entry point is the dialog in Main. The destination and the
// two accepted builds are fixed. No files beside the EXE are trusted.
internal static class DuetUpdate
{
    private const string Title = "Duet Synth   |   Windows x64 VST3";
    private const string SynthHash = "F591D7A4B75A2CDBE8BF86F64818EC65A84169C2B779BCF122AC9B08B9EA52A1";

    [StructLayout(LayoutKind.Sequential)]
    private struct FileInfoByHandle
    {
        public uint Attributes;
        public System.Runtime.InteropServices.ComTypes.FILETIME Created, Accessed, Written;
        public uint Volume, SizeHigh, SizeLow, Links, IndexHigh, IndexLow;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool GetFileInformationByHandle(SafeFileHandle file, out FileInfoByHandle info);

    private static void CheckDirectory(DirectoryInfo dir)
    {
        if (dir.Parent != null) CheckDirectory(dir.Parent);
        var attrs = File.GetAttributes(dir.FullName);
        if ((attrs & (FileAttributes.Directory | FileAttributes.ReparsePoint)) != FileAttributes.Directory)
            throw new IOException("The VST3 path must use ordinary directories.\n" + dir.FullName);
    }

    private static string FileDigest(string path, bool exclusive)
    {
        if ((File.GetAttributes(path) & (FileAttributes.Directory | FileAttributes.ReparsePoint)) != 0)
            throw new IOException("Expected a regular file without redirection.\n" + path);

        // A mapped DLL can have no ordinary open handle and still prevent a write.
        using (var file = new FileStream(path, FileMode.Open,
            exclusive ? FileAccess.ReadWrite : FileAccess.Read, exclusive ? FileShare.None : FileShare.Read))
        {
            FileInfoByHandle info;
            if (!GetFileInformationByHandle(file.SafeFileHandle, out info))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            if (info.Links != 1 || (info.Attributes & (uint)FileAttributes.ReparsePoint) != 0)
                throw new IOException("Linked files cannot be updated.\n" + path);
            using (var hash = SHA256.Create())
                return BitConverter.ToString(hash.ComputeHash(file)).Replace("-", "");
        }
    }

    private static void CheckFile(string path, string expected, bool exclusive)
    {
        if (FileDigest(path, exclusive) != expected)
            throw new IOException("Unexpected SHA-256. The file does not match this Duet release.\n" + path);
    }

    private static bool Absent(string path)
    {
        try { File.GetAttributes(path); }
        catch (FileNotFoundException) { return true; }
        return false;
    }

    private static void RequireAbsent(string path)
    {
        if (!Absent(path)) throw new IOException("An existing file will be preserved.\n" + path);
    }

    private static Stream Resource(string name)
    {
        Stream data = Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
        if (data == null) throw new InvalidDataException("Missing embedded resource " + name);
        return data;
    }

    // A fresh install has no predecessor. Only a verified 0.7.0 can be replaced.
    private sealed class Module
    {
        internal readonly string Name, Target, Backup, OldHash, NewHash, Temporary;
        internal readonly bool Restore;
        internal bool Needed, OwnStage, Fresh;

        internal Module(string folder, bool restore)
        {
            Name = "Duet Synth.vst3";
            Target = Path.Combine(folder, Name);
            Backup = Path.Combine(folder, "Duet Synth.v0.7.0.bak");
            Temporary = Path.Combine(folder, ".duet-" + Guid.NewGuid().ToString("N") + ".tmp");
            OldHash = SynthHash;
            Restore = restore;
            using (var reader = new StreamReader(Resource(Name + ".sha256")))
                NewHash = reader.ReadToEnd().Trim();
            if (NewHash.Length != 64 || NewHash == OldHash || Array.Exists(NewHash.ToCharArray(), c => !Uri.IsHexDigit(c)))
                throw new InvalidDataException("Invalid embedded digest for " + Name);
        }

        private void Verify(bool old, bool exclusive)
        {
            CheckFile(Target, old ? OldHash : NewHash, exclusive);
            if (old || Fresh) RequireAbsent(Backup);
            else CheckFile(Backup, OldHash, exclusive);
        }

        internal void Inspect()
        {
            if (Absent(Target))
            {
                if (Restore) throw new IOException("No installation to restore.");
                RequireAbsent(Backup);
                Fresh = Needed = true;
                return;
            }
            string hash = FileDigest(Target, true);
            if (hash != OldHash && hash != NewHash)
                throw new IOException("Unexpected SHA-256. This updater only accepts the matching Duet builds.\n" + Target);
            bool old = hash == OldHash;
            if (old) RequireAbsent(Backup);
            else if (!Restore && Absent(Backup)) Fresh = true;
            else CheckFile(Backup, OldHash, true);
            Needed = old != Restore;
        }

        internal void Stage()
        {
            if (!Needed || Restore) return;
            using (var resource = Resource(Name))
            using (var output = new FileStream(Temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                OwnStage = true;
                resource.CopyTo(output);
                output.Flush(true);
            }
            CheckFile(Temporary, NewHash, true);
        }

        internal void Precommit()
        {
            if (Fresh) { RequireAbsent(Target); RequireAbsent(Backup); }
            else Verify(!Restore, true);
            if (Restore) RequireAbsent(Temporary);
            else CheckFile(Temporary, NewHash, true);
        }

        internal void Replace()
        {
            // Retain the displaced file until the replacement passes verification.
            if (Fresh)
            {
                File.Move(Temporary, Target);
                OwnStage = false;
            }
            else if (Restore) File.Replace(Backup, Target, Temporary);
            else
            {
                File.Replace(Temporary, Target, Backup);
                OwnStage = false;
            }
            VerifyFinal();
        }

        internal void VerifyFinal()
        {
            Verify(Restore, false);
            if (Needed && Restore) CheckFile(Temporary, NewHash, false);
        }

        internal void RollBack()
        {
            if (Fresh)
            {
                // Never remove a file we did not successfully move there.
                if (!OwnStage)
                {
                    CheckFile(Target, NewHash, true);
                    File.Move(Target, Temporary);
                    OwnStage = true;
                }
                RequireAbsent(Target);
                return;
            }
            string saved = Restore ? Temporary : Backup;
            string prior = Restore ? NewHash : OldHash;
            string installed = Restore ? OldHash : NewHash;
            // ReplaceFile can fail after renaming the old file. Inspect the
            // verified state on disk even when File.Replace threw an exception.
            if (Absent(Target))
            {
                CheckFile(saved, prior, true);
                File.Move(saved, Target);
            }
            else if (FileDigest(Target, true) == installed)
            {
                CheckFile(saved, prior, true);
                if (Restore) RequireAbsent(Backup);
                File.Replace(saved, Target, Restore ? Backup : null);
            }
            Verify(!Restore, false);
        }

        internal void Clean(bool committed)
        {
            if (OwnStage && !Absent(Temporary)) File.Delete(Temporary);
            // A failed rollback must leave any displaced new module available.
            if (committed && Restore && Needed)
            {
                CheckFile(Temporary, NewHash, true);
                File.Delete(Temporary);
            }
        }
    }

    private static string Apply(Module module)
    {
        bool committed = false, started = false;
        Exception cause = null;
        var warnings = new List<string>();
        try
        {
            module.Inspect();
            if (!module.Needed) return "";
            module.Stage();
            module.Precommit();
            started = true;
            module.Replace();
            committed = true;
        }
        catch (Exception e)
        {
            cause = e;
            if (started)
            {
                try { module.RollBack(); }
                catch (Exception rollback)
                {
                    warnings.Add("Check " + module.Target + " and " + module.Backup +
                        " before reopening a host. Recovery path " + module.Temporary + "\n" + rollback.Message);
                }
            }
        }
        finally
        {
            try { module.Clean(committed); }
            catch (Exception cleanup) { warnings.Add("Check temporary file " + module.Temporary + "\n" + cleanup.Message); }
        }
        string notes = String.Join("\n\n", warnings.ToArray());
        if (cause != null)
            throw new IOException(cause.Message + "\n\n" + (warnings.Count > 0 ? notes :
                started ? "Returned to the previously verified build." : "The installed plug-in was left unchanged."), cause);
        return notes;
    }

    private static string Swap(string folder, bool restore)
    {
        var dir = new DirectoryInfo(folder);
        if (dir.Parent == null) throw new IOException("Invalid VST3 directory.");
        CheckDirectory(dir.Parent);
        if (!dir.Exists && !restore) dir.Create();
        CheckDirectory(dir);
        // Share the lock name with earlier Synth updaters.
        using (var guard = new FileStream(Path.Combine(folder, ".duet-synth-update.lock"),
            FileMode.CreateNew, FileAccess.Write, FileShare.None, 4096, FileOptions.DeleteOnClose))
            return Apply(new Module(folder, restore));
    }

    private static string RunWithProgress(string folder, bool restore)
    {
        Exception error = null;
        string result = "";
        using (var window = new Form())
        using (var worker = new BackgroundWorker())
        {
            window.Text = restore ? "Restoring Duet Synth" : "Installing Duet Synth and verifying sounds";
            window.StartPosition = FormStartPosition.CenterScreen;
            window.FormBorderStyle = FormBorderStyle.FixedDialog;
            window.ControlBox = false;
            window.Width = 460;
            window.Height = 82;
            window.Controls.Add(new ProgressBar { Dock = DockStyle.Fill, Style = ProgressBarStyle.Marquee });
            bool busy = true;
            window.FormClosing += (s,e) => { if (busy && e.CloseReason == CloseReason.UserClosing) e.Cancel = true; };
            worker.DoWork += (s,e) => { e.Result = Swap(folder, restore); };
            worker.RunWorkerCompleted += (s,e) => {
                error = e.Error;
                if (error == null) result = (string)e.Result;
                busy = false;
                window.Close();
            };
            window.Shown += (s,e) => worker.RunWorkerAsync();
            window.ShowDialog();
        }
        if (error != null) throw new IOException(error.Message, error);
        return result;
    }

    [STAThread]
    private static int Main(string[] args)
    {
        Application.EnableVisualStyles();
        try
        {
            bool restore = args.Length == 1 && string.Equals(args[0], "/restore", StringComparison.OrdinalIgnoreCase);
            if (args.Length != 0 && !restore)
                throw new ArgumentException("Run without arguments to update Duet Synth, or use /restore to restore 0.7.0.");
            using (var id = WindowsIdentity.GetCurrent())
                if (!Environment.Is64BitProcess || !new WindowsPrincipal(id).IsInRole(WindowsBuiltInRole.Administrator))
                    throw new UnauthorizedAccessException("A Windows x64 administrator is required.");
            string common = Environment.GetFolderPath(Environment.SpecialFolder.CommonProgramFiles);
            if (String.IsNullOrEmpty(common) || !Path.IsPathRooted(common))
                throw new IOException("Common Files directory unavailable.");
            string folder = Path.Combine(common, "VST3");
            string detail = restore
                ? "Restore Duet Synth 0.7.0 from its verified backup?"
                : "Install Duet Synth 0.7.1 with Wildcards and the complete factory bank?\n\n" +
                  "A matching 0.7.0 will be backed up as Duet Synth.v0.7.0.bak. Your other plug-ins and presets stay in place.";
            string prompt = detail + "\n\nFolder\n" + folder + "\n\nClose FL Studio and all other plug-in hosts before continuing.";
            if (MessageBox.Show(prompt, Title, MessageBoxButtons.OKCancel, MessageBoxIcon.Question,
                MessageBoxDefaultButton.Button2) != DialogResult.OK) return 2;

            string warnings = RunWithProgress(folder, restore);
            string done = restore ? "Verified Duet Synth 0.7.0."
                : "Verified Duet Synth 0.7.1. Open Library and select Wildcards." +
                  (File.Exists(Path.Combine(folder,"Duet Synth.v0.7.0.bak")) ?
                   "\nRun setup with /restore to return to 0.7.0." : "");
            MessageBox.Show(done + "\n\nReopen FL Studio. Rescan VST3 plug-ins if needed." +
                (warnings.Length == 0 ? "" : "\n\n" + warnings), Title, MessageBoxButtons.OK,
                warnings.Length == 0 ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
            return 0;
        }
        catch (Exception e)
        {
            MessageBox.Show("Could not complete the operation.\n\n" + e.Message +
                "\n\nClose any open plug-in hosts and check the installed file and backup before retrying.",
                Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
