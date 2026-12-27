#include "audioqa/pipeline.hpp"

namespace audioqa {

ProcessResult ProcessingPipeline::run(const AudioBuffer& input, int sample_rate, const std::function<bool()>& cancel) {
    ProcessResult result;
    result.buffer = input;
    history_.clear();
    for (AudioProcessor* processor : processors_) {
        if (cancel && cancel()) {
            result.ok = false;
            result.message = "cancelled";
            return result;
        }
        if (!processor->enabled()) {
            history_.push_back(processor->name() + ":skipped");
            continue;
        }
        processor->validate();
        result = processor->process(result.buffer, sample_rate);
        history_.push_back(processor->name() + (result.ok ? ":ok" : ":error"));
        if (!result.ok) {
            return result;
        }
    }
    return result;
}

}  // namespace audioqa
