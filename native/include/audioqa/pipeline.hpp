#pragma once

#include "audioqa/audio_buffer.hpp"

#include <functional>
#include <string>
#include <vector>

namespace audioqa {

struct ProcessingContext {
    int sample_rate = 48000;
    bool cancelled = false;
};

struct ProcessResult {
    bool ok = true;
    std::string message;
    AudioBuffer buffer;
};

class AudioProcessor {
public:
    virtual ~AudioProcessor() = default;
    virtual std::string name() const = 0;
    virtual void set_enabled(bool enabled) { enabled_ = enabled; }
    virtual bool enabled() const { return enabled_; }
    virtual void validate() const {}
    virtual ProcessResult process(const AudioBuffer& input, int sample_rate) = 0;

protected:
    bool enabled_ = true;
};

class ProcessingPipeline {
public:
    void add(AudioProcessor* processor) { processors_.push_back(processor); }
    ProcessResult run(const AudioBuffer& input, int sample_rate, const std::function<bool()>& cancel = {});
    const std::vector<std::string>& history() const { return history_; }

private:
    std::vector<AudioProcessor*> processors_;
    std::vector<std::string> history_;
};

}  // namespace audioqa
