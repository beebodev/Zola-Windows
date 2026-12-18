namespace Zola.Client.Speech;

/// <summary>
/// Holds an interim line until the next tool.start names the tool.
/// Save, undo, and forget lines are dropped. Other tools release the line at once.
/// Counts interim events. Does not keep their text after the decision.
/// </summary>
internal sealed class InterimHold
{
    private static readonly HashSet<string> QuietTools = new(StringComparer.Ordinal)
    {
        "zola_save",
        "zola_undo",
        "zola_forget_scope",
    };

    private string? _held;
    private bool _heldStreamed;
    private int _turnInterim;

    public int TurnInterimCount => _turnInterim;

    public int SaveTurnInterimCount { get; private set; }

    public void NoteInterim()
    {
        _turnInterim++;
    }

    public void Hold(string? text, bool alreadyStreamed)
    {
        NoteInterim();
        _held = text;
        _heldStreamed = alreadyStreamed;
    }

    public string? TakeForTool(string? toolName)
    {
        if (toolName is not null && QuietTools.Contains(toolName))
        {
            SaveTurnInterimCount = _turnInterim;
            _held = null;
            _heldStreamed = false;
            return null;
        }

        var held = _held;
        ReleasedAlreadyStreamed = _heldStreamed;
        _held = null;
        _heldStreamed = false;
        return held;
    }

    public bool ReleasedAlreadyStreamed { get; private set; }

    public void ResetTurn()
    {
        _held = null;
        _heldStreamed = false;
        _turnInterim = 0;
    }
}
