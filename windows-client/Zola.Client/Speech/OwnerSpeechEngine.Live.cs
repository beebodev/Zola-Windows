namespace Zola.Client.Speech;

internal sealed partial class OwnerSpeechEngine
{
    public OwnerSpeechEngine(ChatSocket chat, SpeechOwnerProcess? owner)
        : this(capture: null, owner, listenOnOwner: true)
    {
        _chat = chat;
        chat.VoiceTranscriptReceived += OnHermesTranscript;
        chat.WakeDetected += OnHermesWake;
        chat.VoiceInterrupted += () => VoiceInterrupted?.Invoke();
    }

    private void OnHermesTranscript(ChatSocket.VoiceTranscript transcript, long epoch)
    {
        _ = transcript;
        _ = epoch;
        DroppedHermesTranscripts++;
    }

    private void OnHermesWake(string phrase, string? profile, bool startNew)
    {
        _ = phrase;
        _ = profile;
        _ = startNew;
        DroppedHermesWakes++;
    }
}
