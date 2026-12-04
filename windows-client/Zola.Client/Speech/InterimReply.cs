namespace Zola.Client.Speech;

/// <summary>
/// PRETOOL-SPEAK: per-turn assistant commentary from <c>message.interim</c>.
/// Speaks/shows only model text (G-NO-PHRASE); seals via owner flush, never by injecting words.
/// </summary>
internal sealed class InterimReply
{
    private readonly List<string> _shown = new();
    private readonly HashSet<string> _keys = new(StringComparer.Ordinal);

    public IReadOnlyList<string> Shown => _shown;

    public readonly record struct Decision(
        bool SpeakAndShow,
        bool SealOnly,
        string Text,
        bool NeedsFlush);

    public Decision Consider(string? text, bool alreadyStreamed)
    {
        // already_streamed: text already rode the delta path — seal only, do not re-speak or re-add.
        if (alreadyStreamed)
        {
            return new Decision(SpeakAndShow: false, SealOnly: true, Text: "", NeedsFlush: true);
        }

        var trimmed = (text ?? string.Empty).Trim();
        if (trimmed.Length == 0)
        {
            return new Decision(SpeakAndShow: false, SealOnly: false, Text: "", NeedsFlush: false);
        }

        var key = NormalizeKey(trimmed);
        if (!_keys.Add(key))
        {
            // Same text twice in one turn → once.
            return new Decision(SpeakAndShow: false, SealOnly: false, Text: "", NeedsFlush: false);
        }

        _shown.Add(trimmed);
        // Always seal after interim text: flush forces a sentence boundary without adding characters
        // (covers missing punctuation and short punctuated lines under the owner's min_len).
        return new Decision(SpeakAndShow: true, SealOnly: false, Text: trimmed, NeedsFlush: true);
    }

    public string ComposeBubble(string finalContent)
    {
        var final = finalContent ?? string.Empty;
        if (_shown.Count == 0)
        {
            return final;
        }

        var head = string.Join("\n\n", _shown);
        if (string.IsNullOrEmpty(final))
        {
            return head;
        }

        return head + "\n\n" + final;
    }

    public void Reset()
    {
        _shown.Clear();
        _keys.Clear();
    }

    internal static string NormalizeKey(string text) =>
        string.Join(' ', text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));

    internal static bool EndsWithSentencePunctuation(string text)
    {
        for (var i = text.Length - 1; i >= 0; i--)
        {
            var c = text[i];
            if (char.IsWhiteSpace(c))
            {
                continue;
            }

            return c is '.' or '!' or '?';
        }

        return false;
    }
}
