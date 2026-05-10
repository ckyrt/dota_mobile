using War3Net.IO.Mpq;
using System.Text.RegularExpressions;

var root = @"E:\dota_mobile\war3_dota_study";
var defaultArchives = new[]
{
    Path.Combine(root, @"raw\mpq\War3Patch.mpq"),
    Path.Combine(root, @"raw\mpq\War3x.mpq"),
    Path.Combine(root, @"raw\mpq\war3.mpq"),
};

var defaultFiles = new[]
{
    @"Units\Human\Rifleman\Rifleman.mdx",
    @"Units\Human\Rifleman\Rifleman.blp",
    @"Units\Human\Footman\Footman.mdx",
    @"Units\Orc\Grunt\Grunt.mdx",
    @"Units\Orc\Grunt\Grunt.blp",
    @"Textures\Dust3x.blp",
    @"Textures\Flame4.blp",
    @"Textures\Footman.blp",
    @"Textures\gutz.blp",
    @"Textures\Shockwave_Ice1.blp",
};

var outputRoot = Path.Combine(root, @"models\original");
var archives = defaultArchives.ToList();
var files = defaultFiles.ToList();
var includeBlpDependencies = true;

for (var i = 0; i < args.Length; i++)
{
    switch (args[i])
    {
        case "--archive":
            archives = new List<string> { RequireValue(args, ++i, "--archive") };
            break;

        case "--file":
            files = new List<string> { RequireValue(args, ++i, "--file") };
            break;

        case "--file-list":
            files = ReadFileList(RequireValue(args, ++i, "--file-list")).ToList();
            break;

        case "--out":
            outputRoot = RequireValue(args, ++i, "--out");
            break;

        case "--no-deps":
            includeBlpDependencies = false;
            break;

        case "--help":
        case "-h":
            PrintHelp();
            return;
    }
}

Directory.CreateDirectory(outputRoot);

var queue = new Queue<string>(files);
var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
var extractedFiles = new List<string>();
var missingFiles = new List<string>();

while (queue.Count > 0)
{
    var file = NormalizeArchivePath(queue.Dequeue());
    if (!seen.Add(file))
    {
        continue;
    }

    var extracted = false;

    foreach (var archivePath in archives)
    {
        if (!File.Exists(archivePath))
        {
            Console.WriteLine($"ARCHIVE_MISSING {archivePath}");
            continue;
        }

        using var archive = MpqArchive.Open(archivePath, loadListFile: true);
        if (!archive.FileExists(file))
        {
            continue;
        }

        var outPath = Path.Combine(
            outputRoot,
            file.Replace('/', Path.DirectorySeparatorChar).Replace('\\', Path.DirectorySeparatorChar));

        Directory.CreateDirectory(Path.GetDirectoryName(outPath)!);

        using (var input = archive.OpenFile(file))
        using (var output = File.Create(outPath))
        {
            input.CopyTo(output);
        }

        Console.WriteLine($"EXTRACTED {file} from {Path.GetFileName(archivePath)} -> {outPath}");
        extractedFiles.Add(file);
        extracted = true;

        if (includeBlpDependencies && file.EndsWith(".mdx", StringComparison.OrdinalIgnoreCase))
        {
            foreach (var texturePath in FindBlpReferences(outPath))
            {
                queue.Enqueue(texturePath);
            }
        }

        break;
    }

    if (!extracted)
    {
        Console.WriteLine($"MISS {file}");
        missingFiles.Add(file);
    }
}

Console.WriteLine($"SUMMARY extracted={extractedFiles.Count} missing={missingFiles.Count} out={outputRoot}");

static string RequireValue(string[] args, int index, string option)
{
    if (index >= args.Length)
    {
        throw new ArgumentException($"Missing value for {option}.");
    }

    return args[index];
}

static void PrintHelp()
{
    Console.WriteLine("""
    MpqExtract

    Default:
      dotnet run --project tools\MpqExtract

    Extract one file:
      dotnet run --project tools\MpqExtract -- --archive raw\mpq\war3.mpq --file Units\Human\Rifleman\Rifleman.mdx --out models\original

    Extract a file list and auto-copy .blp dependencies referenced by .mdx:
      dotnet run --project tools\MpqExtract -- --file-list config\heroes_20_models.txt --out models\original\heroes_20
    """);
}

static IEnumerable<string> ReadFileList(string path)
{
    foreach (var rawLine in File.ReadLines(path))
    {
        var line = rawLine;
        var comment = line.IndexOf('#');
        if (comment >= 0)
        {
            line = line[..comment];
        }

        line = line.Trim();
        if (line.Length > 0)
        {
            yield return line;
        }
    }
}

static string NormalizeArchivePath(string path)
{
    return path.Trim().Replace('/', '\\');
}

static IEnumerable<string> FindBlpReferences(string mdxPath)
{
    var bytes = File.ReadAllBytes(mdxPath);
    var text = System.Text.Encoding.Latin1.GetString(bytes);
    var matches = Regex.Matches(text, @"[A-Za-z0-9_\\/ .-]+\.blp", RegexOptions.IgnoreCase);

    return matches
        .Select(match => NormalizeArchivePath(match.Value))
        .Where(path => !path.Contains('\0'))
        .Distinct(StringComparer.OrdinalIgnoreCase);
}
