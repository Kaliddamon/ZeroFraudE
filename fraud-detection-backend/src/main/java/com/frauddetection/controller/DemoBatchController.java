package com.frauddetection.controller;

import com.frauddetection.dto.request.DemoBatchAnalyzeRequest;
import com.frauddetection.dto.response.DemoBatchAnalyzeResponse;
import com.frauddetection.service.DemoBatchAnalysisService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/demo/transaction-batches")
@Tag(name = "Demo Batch", description = "Isolated demo batch analysis with ephemeral per-batch state")
public class DemoBatchController {

    private final DemoBatchAnalysisService service;

    public DemoBatchController(DemoBatchAnalysisService service) {
        this.service = service;
    }

    @PostMapping("/analyze")
    @Operation(summary = "Analyze a batch of transactions sequentially (demo only, no persistence)")
    public ResponseEntity<DemoBatchAnalyzeResponse> analyze(@Valid @RequestBody DemoBatchAnalyzeRequest request) {
        DemoBatchAnalyzeResponse response = service.analyze(request);
        return ResponseEntity.ok(response);
    }
}