import "dotenv/config";

import { prisma } from "../lib/prisma";
import { analysisQueue } from "../lib/queue/analysis-queue";

async function rerunAnalysis(hackathonId: string) {
    try {
        const hackathon = await prisma.hackathon.findUnique({
            where: { id: hackathonId },
        });

        if (!hackathon) {
            throw new Error("Hackathon not found");
        }

        // Reset analysis status
        await prisma.hackathon.update({
            where: { id: hackathonId },
            data: {
                analysisStatus: "PENDING",
                analysisStartedAt: null,
                analysisCompletedAt: null,
            },
        });

        // Add a fresh analysis job
        const job = await analysisQueue.add(
            "analyze-repository",
            { hackathonId },
            {
                jobId: `hackathon-${hackathonId}-rerun-${Date.now()}`,
                attempts: 3,
                backoff: {
                    type: "exponential",
                    delay: 5000,
                },
                removeOnComplete: 500,
                removeOnFail: false,
            }
        );

        console.log(`Analysis queued successfully! Job ID: ${job.id}`);
    } catch (error) {
        console.error("Failed to rerun analysis:", error);
    } finally {
        await prisma.$disconnect();
    }
}

const hackathonId = process.argv[2];

if (!hackathonId) {
    console.error("Usage: npm run analysis:rerun -- <hackathonId>");
    process.exit(1);
}

rerunAnalysis(hackathonId);