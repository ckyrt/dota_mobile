$ErrorActionPreference = "Stop"

$stormDll = "E:\software\WarcraftIII1.26a\WarcraftIII 1.26a\Storm.dll"
$outputRoot = "E:\dota_mobile\war3_dota_study\models\original"
$archives = @(
    "E:\dota_mobile\war3_dota_study\raw\mpq\War3Patch.mpq",
    "E:\dota_mobile\war3_dota_study\raw\mpq\War3x.mpq",
    "E:\dota_mobile\war3_dota_study\raw\mpq\war3.mpq"
)

$files = @(
    "Units\Human\Rifleman\Rifleman.mdx",
    "Units\Human\Rifleman\Rifleman.blp",
    "Units\Human\Footman\Footman.mdx",
    "Units\Human\Footman\Footman.blp",
    "Units\Orc\Grunt\Grunt.mdx",
    "Units\Orc\Grunt\Grunt.blp"
)

$source = @"
using System;
using System.IO;
using System.Runtime.InteropServices;

public static class StormExtract32 {
    [DllImport(@"$stormDll", CharSet=CharSet.Ansi, SetLastError=true)]
    private static extern bool SFileOpenArchive(string filename, uint priority, uint flags, out IntPtr handle);

    [DllImport(@"$stormDll", CharSet=CharSet.Ansi, SetLastError=true)]
    private static extern bool SFileCloseArchive(IntPtr handle);

    [DllImport(@"$stormDll", CharSet=CharSet.Ansi, SetLastError=true)]
    private static extern bool SFileOpenFileEx(IntPtr archive, string filename, uint searchScope, out IntPtr file);

    [DllImport(@"$stormDll", CharSet=CharSet.Ansi, SetLastError=true)]
    private static extern bool SFileCloseFile(IntPtr file);

    [DllImport(@"$stormDll", SetLastError=true)]
    private static extern uint SFileGetFileSize(IntPtr file, out uint fileSizeHigh);

    [DllImport(@"$stormDll", SetLastError=true)]
    private static extern bool SFileReadFile(IntPtr file, byte[] buffer, uint bytesToRead, out uint bytesRead, IntPtr overlapped);

    public static bool ExtractKnown(string archivePath, string internalPath, string outputRoot) {
        IntPtr archive;
        if (!SFileOpenArchive(archivePath, 0, 0, out archive)) {
            Console.WriteLine("OPEN_ARCHIVE_FAIL " + archivePath + " err=" + Marshal.GetLastWin32Error());
            return false;
        }

        try {
            IntPtr file;
            if (!SFileOpenFileEx(archive, internalPath, 0, out file)) {
                return false;
            }

            try {
                uint high;
                uint size = SFileGetFileSize(file, out high);
                if (high != 0 || size == 0xFFFFFFFF) {
                    Console.WriteLine("BAD_SIZE " + internalPath + " err=" + Marshal.GetLastWin32Error());
                    return false;
                }

                byte[] buffer = new byte[size];
                uint read;
                if (!SFileReadFile(file, buffer, size, out read, IntPtr.Zero)) {
                    Console.WriteLine("READ_FAIL " + internalPath + " err=" + Marshal.GetLastWin32Error());
                    return false;
                }

                string outPath = Path.Combine(
                    outputRoot,
                    internalPath.Replace('/', Path.DirectorySeparatorChar).Replace('\\', Path.DirectorySeparatorChar)
                );
                Directory.CreateDirectory(Path.GetDirectoryName(outPath));
                File.WriteAllBytes(outPath, buffer);
                Console.WriteLine("EXTRACTED " + internalPath + " bytes=" + read);
                return true;
            } finally {
                SFileCloseFile(file);
            }
        } finally {
            SFileCloseArchive(archive);
        }
    }
}
"@

Add-Type -TypeDefinition $source

foreach ($file in $files) {
    $found = $false
    foreach ($archive in $archives) {
        if ([StormExtract32]::ExtractKnown($archive, $file, $outputRoot)) {
            $found = $true
            break
        }
    }

    if (-not $found) {
        Write-Output "MISS $file"
    }
}
