// Get references to the HTML elements we need to interact with
const recordButton = document.getElementById('recordButton');
const statusElement = document.getElementById('status');
const chatWindow = document.getElementById('chat-window');
const languageSelect = document.getElementById('language-select');
const textForm = document.getElementById('text-form');
const textInput = document.getElementById('text-input');
const voiceResponseCheckbox = document.getElementById('voice-response-checkbox');
const stopButton = document.getElementById('stopButton'); // Get the stop button

// Variables to handle audio recording
let isRecording = false;
let mediaRecorder;
let audioChunks =[];

// Function to add a message to the chat window
function addMessage(text, sender) {
    const messageElement = document.createElement('div');
    messageElement.classList.add('message', `${sender}-message`);
    messageElement.innerHTML = `<p>${text}</p>`;
    chatWindow.appendChild(messageElement);
    // Scroll to the bottom of the chat window to see the new message
    chatWindow.scrollTop = chatWindow.scrollHeight;
}

// Function to handle the response from the bot
function handleBotResponse(data) {
    // Display the bot's text message
    addMessage(data.botText, 'bot');

    // If the "Enable Voice Response" checkbox is ticked, speak the response
    if (voiceResponseCheckbox.checked) {
        // Use the browser's built-in speech synthesis
        const utterance = new SpeechSynthesisUtterance(data.botText);

        // Map the language code from the dropdown to the speech synthesis language code
        const selectedLanguage = languageSelect.value;
        const langMap = {
            'en': 'en-US', 'hi': 'hi-IN', 'kn': 'kn-IN', 'ta': 'ta-IN',
            'te': 'te-IN', 'bn': 'bn-IN', 'mr': 'mr-IN', 'gu': 'gu-IN'
        };
        
        // Set the language for the utterance, defaulting to US English
        utterance.lang = langMap[selectedLanguage] || 'en-US';

        // Show the stop button and hide the record button when speech begins
        stopButton.classList.remove('hidden');
        recordButton.classList.add('hidden');

        // Hide the stop button when speech ends naturally
        utterance.onend = () => {
            stopButton.classList.add('hidden');
            recordButton.classList.remove('hidden');
        };
        
        // Speak the text
        speechSynthesis.speak(utterance);
    }
}

// --- Event Listener for Stop Button ---
stopButton.addEventListener('click', () => {
    speechSynthesis.cancel(); // Stop the speech
    stopButton.classList.add('hidden'); // Hide the stop button
    recordButton.classList.remove('hidden'); // Show the record button
});

// --- Event Listener for Text Input ---
textForm.addEventListener('submit', (event) => {
    event.preventDefault(); // Prevent the form from reloading the page
    speechSynthesis.cancel(); // Stop any ongoing speech
    stopButton.classList.add('hidden');
    recordButton.classList.remove('hidden');

    const userText = textInput.value.trim();
    if (userText) {
        addMessage(userText, 'user');
        sendTextToServer(userText);
        textInput.value = ''; // Clear the input field
    }
});

// Function to send the user's text to our backend server
async function sendTextToServer(text) {
    statusElement.textContent = 'Processing...';
    const selectedLanguage = languageSelect.value;

    try {
        const response = await fetch('http://localhost:5000/process_text', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: text, language: selectedLanguage })
        });

        if (!response.ok) throw new Error(`Server error: ${response.statusText}`);

        const data = await response.json();
        handleBotResponse(data);
        statusElement.textContent = 'Click the mic to speak, or type a message below.';

    } catch (error) {
        console.error('Error sending text to server:', error);
        statusElement.textContent = 'Error processing message. Please try again.';
        addMessage('Sorry, I had trouble processing that. Could you try again?', 'bot');
    }
}

// --- Main Recording Logic ---
recordButton.addEventListener('click', async () => {
    speechSynthesis.cancel(); // Stop any ongoing speech
    stopButton.classList.add('hidden');
    recordButton.classList.remove('hidden');

    if (!isRecording) {
        // --- Start Recording ---
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            mediaRecorder.ondataavailable = event => audioChunks.push(event.data);
            mediaRecorder.onstop = sendAudioToServer;
            mediaRecorder.start();
            isRecording = true;
            recordButton.classList.add('recording');
            statusElement.textContent = 'Recording... Click the mic to stop.';
        } catch (error) {
            console.error("Error accessing microphone:", error);
            statusElement.textContent = 'Could not access microphone. Please grant permission.';
        }
    } else {
        // --- Stop Recording ---
        mediaRecorder.stop();
        isRecording = false;
        recordButton.classList.remove('recording');
        statusElement.textContent = 'Processing...';
    }
});

// Function to send the recorded audio to our backend server
async function sendAudioToServer() {
    const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
    audioChunks = [];

    const formData = new FormData();
    formData.append('audio', audioBlob, 'user_audio.webm');
    const selectedLanguage = languageSelect.value;
    formData.append('language', selectedLanguage);

    try {
        const response = await fetch('http://localhost:5000/process_audio', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) throw new Error(`Server error: ${response.statusText}`);

        const data = await response.json();
        if (data.userText) addMessage(data.userText, 'user');
        handleBotResponse(data);
        statusElement.textContent = 'Click the mic to speak, or type a message below.';

    } catch (error) {
        console.error('Error sending audio to server:', error);
        statusElement.textContent = 'Error processing audio. Please try again.';
        addMessage('Sorry, I had trouble understanding that. Could you try again?', 'bot');
    }
}

