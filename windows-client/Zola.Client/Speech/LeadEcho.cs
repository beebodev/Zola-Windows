using System.Text;

namespace Zola.Client.Speech;

// SP1-T2: count only. A leading echo does not change admission — SP-D12
internal static class LeadEcho
{
    public static int Match(string candidate, string opening)
    {
        var heard = Words(candidate, 5);
        var tail = Words(opening, int.MaxValue);
        if (tail.Count > 8)
        {
            tail = tail.GetRange(tail.Count - 8, 8);
        }

        var best = 0;
        for (var start = 0; start < tail.Count; start++)
        {
            var count = 0;
            while (count < heard.Count
                && start + count < tail.Count
                && heard[count] == tail[start + count])
            {
                count++;
            }

            if (count > best)
            {
                best = count;
            }
        }

        return best;
    }

    private static List<string> Words(string text, int take)
    {
        var words = new List<string>();
        var current = new StringBuilder();
        foreach (var ch in (text ?? "").ToLowerInvariant())
        {
            if (ch is >= 'a' and <= 'z')
            {
                current.Append(ch);
                continue;
            }

            if (current.Length == 0)
            {
                continue;
            }

            words.Add(current.ToString());
            current.Clear();
            if (words.Count == take)
            {
                return words;
            }
        }

        if (current.Length > 0 && words.Count < take)
        {
            words.Add(current.ToString());
        }

        return words;
    }
}
