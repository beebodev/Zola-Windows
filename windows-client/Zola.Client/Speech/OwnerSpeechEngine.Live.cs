namespace Zola.Client.Speech;

internal sealed partial class OwnerSpeechEngine
{
    public OwnerSpeechEngine(ChatSocket chat, SpeechOwnerProcess? owner)
        : this(new HermesSpeechEngine(chat), owner)
    {
    }
}
