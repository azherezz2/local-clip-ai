export const tasks={textGeneration:'text-generation',featureExtraction:'feature-extraction',textClassification:'text-classification',zeroShotClassification:'zero-shot-classification',automaticSpeechRecognition:'automatic-speech-recognition'} as const;
export type Task=typeof tasks[keyof typeof tasks];
