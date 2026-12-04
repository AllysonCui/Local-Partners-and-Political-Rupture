#include <fstream>
#include <iostream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

int main(int argc, char** argv) {
  if(argc != 4) return 2;
  std::ifstream in(argv[1], std::ios::binary);
  std::ofstream counts(argv[2]), audit(argv[3]);
  if(!in || !counts || !audit) return 3;
  std::vector<std::string> countries={"RU","BY","HU","PL","CZ","RO"};
  std::unordered_map<std::string,std::unordered_set<std::string>> ids;
  for(const auto& h:countries) ids[h];
  std::string line; std::getline(in,line);
  unsigned long long rows=0, malformed=0, matching=0, duplicates=0;
  while(std::getline(in,line)) {
    ++rows;
    if(!line.empty() && line.back()=='\r') line.pop_back();
    auto last=line.rfind('\t');
    if(last==std::string::npos) {++malformed;continue;}
    if(line.substr(last+1)!="C") continue;
    auto penult=line.rfind('\t',last-1);
    if(penult==std::string::npos) {++malformed;continue;}
    auto country=line.substr(penult+1,last-penult-1);
    auto it=ids.find(country); if(it==ids.end()) continue;
    auto first=line.find('\t');
    if(first==std::string::npos || first==0) {++malformed;continue;}
    ++matching;
    if(!it->second.insert(line.substr(0,first)).second) ++duplicates;
    if(rows%50000000==0) std::cerr<<"Rows scanned: "<<rows<<"\n";
  }
  if(!in.eof()) return 4;
  counts<<"host,total_orbis_companies\n";
  for(const auto& h:countries) counts<<h<<","<<ids[h].size()<<"\n";
  audit<<"{\"full_file_scanned\":true,\"rows\":"<<rows
       <<",\"matching_company_rows\":"<<matching<<",\"duplicate_matching_ids\":"
       <<duplicates<<",\"malformed_rows\":"<<malformed<<"}\n";
  std::cerr<<"Complete; rows="<<rows<<"; matched="<<matching<<"; duplicates="<<duplicates<<"\n";
}
