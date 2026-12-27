class MicProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.samples = new Int16Array(1600);  // 0.1 s at 16 kHz
    this.count = 0;
  }

  process(inputs) {
    for (const sample of inputs[0][0] ?? []) {
      this.samples[this.count++] = Math.max(-1, Math.min(1, sample)) * 32767;
      if (this.count === 1600) {
        this.port.postMessage(this.samples.slice().buffer);
        this.count = 0;
      }
    }
    return true;
  }
}

registerProcessor("mic-processor", MicProcessor);